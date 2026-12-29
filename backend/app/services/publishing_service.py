from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.config import get_fernet, get_settings
from app.database.models import (
    AnalyticsRecord,
    ConnectedAccount,
    ContentProject,
    MediaAsset,
    PublishingRecord,
)
from app.providers.base import record_provider_call


def compute_publish_hash(project_id: str, video_sha256: str, title: str) -> str:
    payload = f"{project_id}:{video_sha256}:{title.strip().lower()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class PublishingService:
    """Official YouTube Data API v3 + Official Instagram Graph API + compliant Manual Export Pack."""

    def __init__(self) -> None:
        self.cfg = get_settings()

    def build_youtube_auth_url(self, state: str = "caif") -> dict[str, Any]:
        if not self.cfg.youtube_client_id or not self.cfg.youtube_client_secret:
            return {"ok": False, "error": "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET are not configured in .env."}
        params = {
            "client_id": self.cfg.youtube_client_id,
            "redirect_uri": self.cfg.youtube_redirect_uri,
            "response_type": "code",
            "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly",
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return {"ok": True, "auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"}

    def exchange_youtube_code(self, db: Session, workspace_id: str, user_id: str, code: str) -> dict[str, Any]:
        if not self.cfg.youtube_client_id or not self.cfg.youtube_client_secret:
            return {"ok": False, "error": "YouTube OAuth credentials not configured."}
        fernet = get_fernet(self.cfg)
        try:
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "code": code,
                        "client_id": self.cfg.youtube_client_id,
                        "client_secret": self.cfg.youtube_client_secret,
                        "redirect_uri": self.cfg.youtube_redirect_uri,
                        "grant_type": "authorization_code",
                    },
                )
                r.raise_for_status()
                tok = r.json()
                access = tok.get("access_token", "")
                refresh = tok.get("refresh_token", "")
                # Inspect existing YouTube channel (snippet + statistics + custom URL)
                ch = client.get(
                    "https://www.googleapis.com/youtube/v3/channels",
                    params={"part": "snippet,statistics,contentDetails", "mine": "true"},
                    headers={"Authorization": f"Bearer {access}"},
                )
                ch_data = ch.json().get("items", [{}])[0] if ch.status_code == 200 else {}
                snippet = ch_data.get("snippet", {})
                stats = ch_data.get("statistics", {})
                handle = snippet.get("title", "Connected YouTube Channel")
                ch_id = ch_data.get("id", "")
                extra_info = {
                    "custom_url": snippet.get("customUrl", ""),
                    "subscriber_count": int(stats.get("subscriberCount", 0)) if stats.get("subscriberCount") else None,
                    "video_count": int(stats.get("videoCount", 0)) if stats.get("videoCount") else 0,
                    "view_count": int(stats.get("viewCount", 0)) if stats.get("viewCount") else 0,
                    "inspected_at": datetime.now(timezone.utc).isoformat(),
                }
                # List existing playlists so CAIF organizes into the 3 sections instead of creating duplicates
                pl_r = client.get(
                    "https://www.googleapis.com/youtube/v3/playlists",
                    params={"part": "snippet", "mine": "true", "maxResults": 50},
                    headers={"Authorization": f"Bearer {access}"},
                )
                existing_playlists = {}
                if pl_r.status_code == 200:
                    for item in pl_r.json().get("items", []):
                        existing_playlists[item.get("snippet", {}).get("title", "")] = item.get("id", "")
                extra_info["existing_playlists"] = existing_playlists

            acct = (
                db.query(ConnectedAccount)
                .filter(ConnectedAccount.workspace_id == workspace_id, ConnectedAccount.platform == "youtube")
                .first()
            )
            if not acct:
                acct = ConnectedAccount(user_id=user_id, workspace_id=workspace_id, platform="youtube")
                db.add(acct)
            acct.account_handle = handle
            acct.account_id_ext = ch_id
            acct.account_type = "youtube_channel"
            acct.encrypted_access_token = fernet.encrypt(access.encode("utf-8")).decode("utf-8") if access else ""
            if refresh:
                acct.encrypted_refresh_token = fernet.encrypt(refresh.encode("utf-8")).decode("utf-8")
            acct.scopes = tok.get("scope", "").split()
            acct.extra_meta = extra_info
            acct.status = "connected"
            db.commit()
            db.refresh(acct)

            # Link this primary existing channel across all 3 playlist sections in primary_channel_mode
            from app.database.models import Channel
            for sec in db.query(Channel).filter(Channel.workspace_id == workspace_id).all():
                sec.connected_account_id = acct.id
                if sec.playlist_name in existing_playlists:
                    sec.playlist_id_ext = existing_playlists[sec.playlist_name]
            db.commit()
            return {"ok": True, "channel": handle, "channel_id": ch_id, "stats": extra_info, "warning": "If Google OAuth consent screen is in Testing mode, refresh tokens expire every 7 days."}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:400]}

    def refresh_youtube_token(self, db: Session, account: ConnectedAccount) -> dict[str, Any]:
        """Refresh expired Google OAuth access token using encrypted refresh_token."""
        if not account.encrypted_refresh_token or not self.cfg.youtube_client_id or not self.cfg.youtube_client_secret:
            return {"ok": False, "error": "Refresh token or OAuth client credentials missing."}
        fernet = get_fernet(self.cfg)
        rt = fernet.decrypt(account.encrypted_refresh_token.encode("utf-8")).decode("utf-8")
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": self.cfg.youtube_client_id,
                        "client_secret": self.cfg.youtube_client_secret,
                        "refresh_token": rt,
                        "grant_type": "refresh_token",
                    },
                )
                r.raise_for_status()
                access = r.json().get("access_token", "")
                if not access:
                    raise RuntimeError("No access_token returned on refresh")
            account.encrypted_access_token = fernet.encrypt(access.encode("utf-8")).decode("utf-8")
            db.commit()
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": f"Token refresh failed (reauthorize if 7-day testing expiry): {exc}"}

    def ensure_section_playlist(self, db: Session, account: ConnectedAccount, channel_section) -> str:
        """Reuse matching playlist ID or create missing playlist inside the existing primary channel."""
        if channel_section.playlist_id_ext:
            return channel_section.playlist_id_ext
        if not account.encrypted_access_token:
            return ""
        access = get_fernet(self.cfg).decrypt(account.encrypted_access_token.encode("utf-8")).decode("utf-8")
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.post(
                    "https://www.googleapis.com/youtube/v3/playlists",
                    params={"part": "snippet,status"},
                    headers={"Authorization": f"Bearer {access}", "Content-Type": "application/json"},
                    json={
                        "snippet": {"title": channel_section.playlist_name or channel_section.name, "description": channel_section.description[:400]},
                        "status": {"privacyStatus": "public"},
                    },
                )
                r.raise_for_status()
                pid = str(r.json().get("id", ""))
            if pid:
                channel_section.playlist_id_ext = pid
                db.commit()
            return pid
        except Exception:
            return ""

    def assign_video_to_playlist(self, account: ConnectedAccount, playlist_id: str, video_id: str) -> dict[str, Any]:
        if not playlist_id or not video_id or not account.encrypted_access_token:
            return {"ok": False, "error": "Missing playlist_id, video_id, or access token."}
        access = get_fernet(self.cfg).decrypt(account.encrypted_access_token.encode("utf-8")).decode("utf-8")
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.post(
                    "https://www.googleapis.com/youtube/v3/playlistItems",
                    params={"part": "snippet"},
                    headers={"Authorization": f"Bearer {access}", "Content-Type": "application/json"},
                    json={"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}},
                )
                r.raise_for_status()
            return {"ok": True, "playlist_id": playlist_id}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:300]}

    def upload_youtube_thumbnail(self, account: ConnectedAccount, video_id: str, thumbnail_path: Path) -> dict[str, Any]:
        if not thumbnail_path.is_file() or not video_id or not account.encrypted_access_token:
            return {"ok": False, "error": "Missing thumbnail file, video_id, or access token."}
        access = get_fernet(self.cfg).decrypt(account.encrypted_access_token.encode("utf-8")).decode("utf-8")
        try:
            with httpx.Client(timeout=30.0) as client:
                r = client.post(
                    "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                    params={"videoId": video_id, "uploadType": "media"},
                    headers={"Authorization": f"Bearer {access}", "Content-Type": "image/png"},
                    content=thumbnail_path.read_bytes(),
                )
                r.raise_for_status()
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:300]}

    def upload_youtube_video(
        self,
        db: Session,
        record: PublishingRecord,
        video_path: Path,
        account: ConnectedAccount | None,
        thumbnail_path: Path | None = None,
    ) -> dict[str, Any]:
        """Official YouTube Data API v3 resumable upload. Enforces approval + QA gate & never fakes success."""
        from app.database.models import Channel, QualityReport
        latest_qa = db.query(QualityReport).filter(QualityReport.project_id == record.project_id).order_by(QualityReport.created_at.desc()).first()
        if latest_qa and not latest_qa.passed:
            return {"ok": False, "error": f"Blocked by QA gate: latest quality score {latest_qa.overall_score} failed ({'; '.join(latest_qa.defects[:2])})."}
        if record.publish_status == "rejected" or record.approval_status == "rejected":
            return {"ok": False, "error": "Rejected videos cannot be uploaded to YouTube."}
        if record.approval_status != "approved":
            return {"ok": False, "error": "Owner approval is required before uploading to YouTube."}
        if not account or account.status != "connected" or not account.encrypted_access_token:
            return {"ok": False, "error": "No connected YouTube OAuth account. Connect via OAuth first."}
        if not video_path.exists():
            return {"ok": False, "error": f"Video file not found: {video_path}"}

        fernet = get_fernet(self.cfg)
        access_token = fernet.decrypt(account.encrypted_access_token.encode("utf-8")).decode("utf-8")
        # Enforce private default unless owner explicitly approves public
        privacy = record.privacy_status if record.privacy_status in ("private", "unlisted", "public") else "private"
        metadata = {
            "snippet": {
                "title": (record.title or "Untitled CAIF Video")[:100],
                "description": (record.description or "")[:5000],
                "tags": (record.tags or [])[:20],
                "categoryId": "22",
            },
            "status": {"privacyStatus": privacy},
        }
        try:
            video_bytes = video_path.read_bytes()
            with httpx.Client(timeout=180.0) as client:
                init_r = client.post(
                    "https://www.googleapis.com/upload/youtube/v3/videos",
                    params={"uploadType": "resumable", "part": "snippet,status"},
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json; charset=UTF-8",
                        "X-Upload-Content-Length": str(len(video_bytes)),
                        "X-Upload-Content-Type": "video/mp4",
                    },
                    content=json.dumps(metadata),
                )
                init_r.raise_for_status()
                upload_url = init_r.headers.get("Location")
                if not upload_url:
                    raise RuntimeError("Missing resumable upload Location header from YouTube API")
                up_r = client.put(
                    upload_url,
                    headers={"Content-Type": "video/mp4", "Content-Length": str(len(video_bytes))},
                    content=video_bytes,
                )
                up_r.raise_for_status()
                resp = up_r.json()
            vid_id = str(resp.get("id", ""))
            record.external_id = vid_id
            record.external_url = f"https://www.youtube.com/watch?v={vid_id}" if vid_id else ""
            record.publish_status = "published"
            record.platform_response = resp
            record.published_at = datetime.now(timezone.utc)
            db.commit()
            # Attach thumbnail & assign to matching section playlist on primary channel
            thumb_ok = False
            playlist_ok = False
            if vid_id and thumbnail_path and thumbnail_path.is_file():
                thumb_ok = self.upload_youtube_thumbnail(account, vid_id, thumbnail_path).get("ok", False)
            proj = db.query(ContentProject).filter(ContentProject.id == record.project_id).first()
            if vid_id and proj:
                ch_sec = db.query(Channel).filter(Channel.channel_key == proj.channel_key).first()
                if ch_sec:
                    pid = self.ensure_section_playlist(db, account, ch_sec)
                    if pid:
                        playlist_ok = self.assign_video_to_playlist(account, pid, vid_id).get("ok", False)
            record_provider_call(db, "youtube_data_v3", "publishing", units=1.0, status_code=up_r.status_code)
            return {"ok": True, "video_id": vid_id, "url": record.external_url, "privacy_status": privacy, "thumbnail_uploaded": thumb_ok, "playlist_assigned": playlist_ok}
        except Exception as exc:
            record.publish_status = "failed"
            record.error_message = str(exc)[:400]
            db.commit()
            record_provider_call(db, "youtube_data_v3", "publishing", error=str(exc), status_code=0)
            return {"ok": False, "error": str(exc)[:400]}

    def check_instagram_eligibility(self) -> dict[str, Any]:
        missing = []
        if not self.cfg.instagram_app_id:
            missing.append("INSTAGRAM_APP_ID")
        if not self.cfg.instagram_app_secret:
            missing.append("INSTAGRAM_APP_SECRET")
        if not self.cfg.instagram_public_media_base_url:
            missing.append("INSTAGRAM_PUBLIC_MEDIA_BASE_URL (Meta servers require public HTTPS media URL)")
        return {
            "official_api_ready": len(missing) == 0,
            "missing_requirements": missing,
            "account_requirement": "Instagram Professional Account (Business or Creator) — personal accounts cannot publish via API.",
            "rate_limit": "50 posts per rolling 24h window",
            "fallback": "Manual Export Pack ZIP (video + thumbnail + caption + hashtags + metadata JSON) is ready.",
        }

    def publish_instagram_reel(
        self,
        db: Session,
        record: PublishingRecord,
        ig_user_id: str,
        public_video_url: str,
        account: ConnectedAccount | None,
    ) -> dict[str, Any]:
        """Official Meta Graph API two-step container publishing for Instagram Reels.

        Requires Professional Account, instagram_content_publish permission, valid token,
        owner approval, passing QA, and a publicly accessible HTTPS video URL.
        Never uses unofficial automation.
        """
        from app.database.models import QualityReport
        if not public_video_url.startswith("https://"):
            return {"ok": False, "error": "Meta servers require a publicly accessible HTTPS media URL (localhost/file paths fail)."}
        if record.approval_status != "approved":
            return {"ok": False, "error": "Owner approval required before Instagram publishing."}
        latest_qa = db.query(QualityReport).filter(QualityReport.project_id == record.project_id).order_by(QualityReport.created_at.desc()).first()
        if latest_qa and not latest_qa.passed:
            return {"ok": False, "error": f"Blocked by QA gate (score {latest_qa.overall_score})."}
        if not account or account.status != "connected" or not account.encrypted_access_token:
            return {"ok": False, "error": "No connected Instagram Professional OAuth account."}
        access_token = get_fernet(self.cfg).decrypt(account.encrypted_access_token.encode("utf-8")).decode("utf-8")
        caption = f"{record.title}\n\n{record.description}"[:2100]
        try:
            with httpx.Client(timeout=60.0) as client:
                # Step 1: Create REELS media container
                c_r = client.post(
                    f"https://graph.facebook.com/v21.0/{ig_user_id}/media",
                    data={"media_type": "REELS", "video_url": public_video_url, "caption": caption, "access_token": access_token},
                )
                c_r.raise_for_status()
                creation_id = str(c_r.json().get("id", ""))
                if not creation_id:
                    raise RuntimeError("Missing creation_id from Instagram container API.")
                # Step 2: Publish container
                p_r = client.post(
                    f"https://graph.facebook.com/v21.0/{ig_user_id}/media_publish",
                    data={"creation_id": creation_id, "access_token": access_token},
                )
                p_r.raise_for_status()
                pub_id = str(p_r.json().get("id", ""))
            record.external_id = pub_id
            record.publish_status = "published"
            record.platform_response = p_r.json()
            record.published_at = datetime.now(timezone.utc)
            db.commit()
            return {"ok": True, "instagram_media_id": pub_id, "creation_id": creation_id}
        except Exception as exc:
            record.publish_status = "failed"
            record.error_message = str(exc)[:400]
            db.commit()
            return {"ok": False, "error": str(exc)[:400]}

    def create_manual_export_pack(
        self,
        project: ContentProject,
        video_asset: MediaAsset | None,
        thumb_asset: MediaAsset | None,
        record: PublishingRecord,
    ) -> dict[str, Any]:
        """Generate a ready-to-upload compliant ZIP package for Instagram or manual YouTube upload."""
        export_dir = self.cfg.storage_dir / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        zip_path = export_dir / f"{record.platform}_{project.id[:8]}_{record.id[:8]}.zip"
        meta = {
            "platform": record.platform,
            "project_id": project.id,
            "title": record.title or project.title,
            "description": record.description or project.seo_metadata.get("description", ""),
            "tags": record.tags or project.seo_metadata.get("tags", []),
            "category": project.category,
            "language": project.language,
            "aspect_ratio": project.aspect_ratio,
            "privacy_status": record.privacy_status,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "note": "Created by Creator AI Factory (₹0 compliant export pack). Review before posting.",
        }
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("metadata.json", json.dumps(meta, indent=2))
            caption = f"{meta['title']}\n\n{meta['description']}\n\n" + " ".join(f"#{t.replace(' ', '')}" for t in meta["tags"][:15])
            zf.writestr("caption.txt", caption)
            if video_asset and Path(video_asset.file_path).exists():
                zf.write(video_asset.file_path, arcname=f"video_{Path(video_asset.file_path).name}")
            if thumb_asset and Path(thumb_asset.file_path).exists():
                zf.write(thumb_asset.file_path, arcname=f"thumbnail_{Path(thumb_asset.file_path).name}")
        return {"ok": True, "path": str(zip_path), "size_bytes": zip_path.stat().st_size}

    def fetch_youtube_video_stats(self, db: Session, record: PublishingRecord, account: ConnectedAccount | None) -> dict[str, Any]:
        """Fetch real video statistics via official YouTube Data API v3."""
        if not record.external_id:
            return {"ok": False, "error": "No external YouTube video ID recorded yet."}
        params: dict[str, Any] = {"part": "statistics", "id": record.external_id}
        headers: dict[str, str] = {}
        if self.cfg.youtube_api_key:
            params["key"] = self.cfg.youtube_api_key
        elif account and account.encrypted_access_token:
            token = get_fernet(self.cfg).decrypt(account.encrypted_access_token.encode("utf-8")).decode("utf-8")
            headers["Authorization"] = f"Bearer {token}"
        else:
            return {"ok": False, "error": "Neither YOUTUBE_API_KEY nor connected OAuth token available."}
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.get("https://www.googleapis.com/youtube/v3/videos", params=params, headers=headers)
                r.raise_for_status()
                items = r.json().get("items", [])
                if not items:
                    return {"ok": False, "error": f"Video {record.external_id} not found on YouTube."}
                stats = items[0].get("statistics", {})
            rec = AnalyticsRecord(
                workspace_id=record.workspace_id,
                project_id=record.project_id,
                publishing_record_id=record.id,
                platform="youtube",
                external_video_id=record.external_id,
                views=int(stats.get("viewCount", 0)),
                likes=int(stats.get("likeCount", 0)),
                comments=int(stats.get("commentCount", 0)),
                is_real_data=True,
                raw_metrics=stats,
            )
            db.add(rec)
            db.commit()
            db.refresh(rec)
            record_provider_call(db, "youtube_data_v3", "analytics", units=1.0, status_code=r.status_code)
            return {"ok": True, "views": rec.views, "likes": rec.likes, "comments": rec.comments}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:400]}
