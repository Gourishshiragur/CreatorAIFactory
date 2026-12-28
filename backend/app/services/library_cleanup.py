from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import AuditLog, ContentProject, MediaAsset, ProductionJob, QualityReport
from app.services.duration_planner import required_min_duration_for_category
from app.services.ffmpeg_service import FFmpegService


class LibraryCleanupService:
    """Scans Video Library using real FFprobe + QualityReport records (not just status labels)
    and safely moves invalid/incomplete/failed videos into a recoverable archive."""

    def __init__(self) -> None:
        self.cfg = get_settings()
        self.ff = FFmpegService()

    def _archive_root(self) -> Path:
        root = self.cfg.storage_dir / "archive" / "invalid_videos"
        root.mkdir(parents=True, exist_ok=True)
        return root

    def _evaluate_video_asset(
        self,
        asset: MediaAsset,
        proj: ContentProject | None,
        latest_qa_by_asset: dict[str, QualityReport],
        latest_qa_by_proj: dict[str, QualityReport],
        active_job_proj_ids: set[str],
    ) -> dict[str, Any]:
        reasons: list[str] = []
        p = Path(asset.file_path) if asset.file_path else None
        probe: dict[str, Any] = {"ok": False}

        # Never flag assets that belong to an actively running render job as invalid mid-flight
        if asset.project_id and asset.project_id in active_job_proj_ids:
            return {
                "asset_id": asset.id,
                "invalid": False,
                "validated": False,
                "in_progress": True,
                "reasons": [],
                "probe": probe,
                "qa_passed": None,
                "qa_defects": [],
            }

        # 1. File existence & corruption check
        if not p or not p.is_file() or p.stat().st_size < 1000:
            reasons.append("missing_or_corrupted_file")
        else:
            probe = self.ff.probe(p)
            if not probe.get("ok") or not probe.get("has_video"):
                reasons.append("ffprobe_corrupted_or_no_video")

        actual_dur = float(probe.get("duration_sec") or asset.duration_sec or 0.0)
        cat_id = proj.category if proj else ""
        fmt_id = proj.format_profile if proj else "youtube_long"
        requires_long = bool(
            proj
            and (
                required_min_duration_for_category(cat_id, fmt_id) >= 120
                or (proj.duration_target_sec or 0) >= 120
            )
        )
        req_min = 120.0 if requires_long else 15.0

        # 2. Failed / cancelled / superseded / preview role checks
        if proj and proj.status == "cancelled":
            reasons.append("cancelled_project")
        if asset.asset_role == "cancelled":
            reasons.append("cancelled_video")
        elif asset.asset_role == "failed":
            reasons.append("render_or_assembly_failed")
        elif asset.asset_role == "superseded":
            reasons.append("superseded_render")
        elif asset.asset_role == "preview":
            reasons.append("preview_only_clip")

        # 3. Real duration thresholds (45s / 60s / 120s for projects needing >= 2 min, or <= 10.5s preview)
        if probe.get("ok"):
            if actual_dur <= 10.5:
                reasons.append(f"short_preview_duration_{actual_dur:.1f}s")
            elif requires_long and actual_dur + 0.5 < 120.0:
                if actual_dur < 45.0:
                    reasons.append(f"duration_under_45s_{actual_dur:.1f}s")
                elif actual_dur < 60.0:
                    reasons.append(f"duration_under_60s_{actual_dur:.1f}s")
                else:
                    reasons.append(f"duration_under_120s_{actual_dur:.1f}s")

            # 4. Audio / Hindi narration / A/V sync checks
            if not probe.get("has_audio"):
                reasons.append("missing_audio_stream")
            else:
                v_dur = float(probe.get("video_duration_sec") or actual_dur)
                a_dur = float(probe.get("audio_duration_sec") or actual_dur)
                if abs(v_dur - a_dur) > 2.5:
                    reasons.append(f"av_sync_mismatch_{abs(v_dur - a_dur):.1f}s")
                loud = self.ff.measure_loudness(p) if p else {"ok": False}
                mean_db = loud.get("mean_volume_db")
                if mean_db is not None and mean_db < -38.0:
                    reasons.append(f"audio_effectively_silent_{mean_db:.1f}db")

        # 5. Selected renderer mismatch check
        if proj and proj.animation_mode in ("blender_bpy", "3d_blender") and asset.provider and asset.provider != "blender_bpy":
            reasons.append(f"engine_mismatch_{asset.provider}")

        # 6. QA report check (asset-specific first, fallback to project report for final asset)
        qa = latest_qa_by_asset.get(asset.id)
        if qa is None and proj and proj.final_video_asset_id == asset.id:
            qa = latest_qa_by_proj.get(proj.id)

        qa_passed: bool | None = None
        qa_defects: list[str] = []
        if qa is not None:
            qa_passed = bool(qa.passed)
            qa_defects = list(qa.defects or [])
            if not qa.passed:
                reasons.append("qa_failed")
                for d in qa_defects:
                    dl = str(d).lower()
                    if "climax" in dl or "ending" in dl or "incomplete screenplay" in dl:
                        reasons.append("missing_scenes_or_climax")
                    if "hindi" in dl or "language" in dl or "voice" in dl:
                        reasons.append("missing_required_hindi_dialogue")
        else:
            # Never treat an unvalidated video as completed/valid!
            reasons.append("unvalidated_no_qa_report")

        # Deduplicate preserving order
        seen: set[str] = set()
        uniq_reasons = [r for r in reasons if not (r in seen or seen.add(r))]

        # A video is ONLY considered validated if it has ZERO invalid reasons, passed QA, and is final
        is_invalid = len(uniq_reasons) > 0
        is_validated = (
            (not is_invalid)
            and asset.asset_role == "final"
            and qa_passed is True
            and bool(probe.get("ok") and probe.get("has_video") and probe.get("has_audio"))
        )
        return {
            "asset_id": asset.id,
            "project_id": asset.project_id,
            "project_title": proj.title if proj else "",
            "title": asset.title or asset.asset_type,
            "file_path": asset.file_path,
            "asset_role": asset.asset_role,
            "provider": asset.provider,
            "duration_sec": round(actual_dur, 2),
            "required_min_sec": req_min if proj else None,
            "invalid": is_invalid,
            "validated": is_validated,
            "in_progress": False,
            "reasons": uniq_reasons,
            "qa_passed": qa_passed,
            "qa_defects": qa_defects[:5],
            "probe_ok": bool(probe.get("ok")),
            "has_audio": bool(probe.get("has_audio")),
            "size_bytes": asset.size_bytes,
        }

    def audit(self, db: Session) -> dict[str, Any]:
        """Scan all existing video assets & projects using FFprobe + QA records."""
        projects = db.query(ContentProject).order_by(ContentProject.created_at.desc()).all()
        proj_map = {p.id: p for p in projects}
        all_videos = db.query(MediaAsset).filter(MediaAsset.asset_type == "video").order_by(MediaAsset.created_at.desc()).all()
        active_videos = [a for a in all_videos if a.asset_role != "archived"]
        archived_videos = [a for a in all_videos if a.asset_role == "archived"]

        jobs = db.query(ProductionJob).all()
        running_proj_ids = {j.project_id for j in jobs if j.project_id and j.status == "running"}
        queued_proj_ids = {
            j.project_id for j in jobs
            if j.project_id and j.status in ("pending", "waiting_for_quota", "waiting_for_provider", "waiting_for_approval")
        }

        qa_rows = db.query(QualityReport).order_by(QualityReport.created_at.desc()).all()
        latest_qa_by_asset: dict[str, QualityReport] = {}
        latest_qa_by_proj: dict[str, QualityReport] = {}
        for qr in qa_rows:
            if qr.video_asset_id and qr.video_asset_id not in latest_qa_by_asset:
                latest_qa_by_asset[qr.video_asset_id] = qr
            if qr.project_id and qr.project_id not in latest_qa_by_proj:
                latest_qa_by_proj[qr.project_id] = qr

        items: list[dict[str, Any]] = []
        invalid_items: list[dict[str, Any]] = []
        valid_items: list[dict[str, Any]] = []
        for a in active_videos:
            res = self._evaluate_video_asset(
                a, proj_map.get(a.project_id or ""),
                latest_qa_by_asset, latest_qa_by_proj, running_proj_ids,
            )
            items.append(res)
            if res["invalid"]:
                invalid_items.append(res)
            elif res["validated"]:
                valid_items.append(res)

        in_progress_projects = sum(
            1 for p in projects
            if p.id in running_proj_ids or p.status in ("producing", "in_progress", "rendering")
        )
        queued_projects = sum(
            1 for p in projects
            if (p.id in queued_proj_ids or p.status in ("queued", "waiting_for_quota", "waiting_for_provider"))
            and p.id not in running_proj_ids
        )

        # Count projects whose final video passed validation (never count unvalidated as completed!)
        valid_proj_ids = {v["project_id"] for v in valid_items if v.get("project_id")}

        cancelled_projects = sum(
            1 for p in projects
            if p.status == "cancelled" and p.id not in running_proj_ids
        )
        counts = {
            "total_projects": len([p for p in projects if p.status != "archived"]),
            "validated_videos": len(valid_items),
            "validated_projects": len(valid_proj_ids),
            "invalid_videos": len(invalid_items),
            "cancelled_projects": cancelled_projects,
            "in_progress_projects": in_progress_projects,
            "queued_projects": queued_projects,
            "archived_videos": len(archived_videos),
        }
        return {
            "counts": counts,
            "invalid_items": invalid_items,
            "valid_items": valid_items,
            "total_scanned_videos": len(active_videos),
        }

    def clean_invalid(self, db: Session, workspace_id: str) -> dict[str, Any]:
        """Safely move all detected invalid/incomplete/failed video assets into a recoverable archive.

        NEVER deletes scripts, story briefs, character references, thumbnails, audio stems,
        user-uploaded reference files, QualityReports, or valid QA-passed videos.
        """
        report = self.audit(db)
        invalid_items = report["invalid_items"]
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        batch_dir = self._archive_root() / ts
        archived: list[dict[str, Any]] = []
        errors: list[str] = []

        proj_map = {p.id: p for p in db.query(ContentProject).all()}
        for item in invalid_items:
            asset = db.query(MediaAsset).filter(MediaAsset.id == item["asset_id"]).first()
            if not asset or asset.asset_type != "video" or asset.asset_role == "archived":
                continue
            orig_path = Path(asset.file_path) if asset.file_path else None
            moved_path = str(asset.file_path)
            file_moved = False
            if orig_path and orig_path.is_file():
                try:
                    batch_dir.mkdir(parents=True, exist_ok=True)
                    dest = batch_dir / f"{asset.id[:8]}_{orig_path.name}"
                    shutil.move(str(orig_path), str(dest))
                    moved_path = str(dest.resolve())
                    file_moved = True
                except Exception as exc:
                    errors.append(f"Could not move {orig_path.name}: {str(exc)[:160]}")
                    continue

            meta = dict(asset.extra_meta or {})
            meta.update({
                "archived_at": datetime.now(timezone.utc).isoformat(),
                "original_path": str(orig_path) if orig_path else "",
                "original_role": asset.asset_role,
                "cleanup_reasons": item["reasons"],
                "qa_defects": item["qa_defects"],
                "qa_passed": item["qa_passed"],
                "file_moved": file_moved,
            })
            asset.extra_meta = meta
            asset.file_path = moved_path
            asset.asset_role = "archived"

            # Detach from project's final_video_asset_id WITHOUT hiding failure status or QA reports
            proj = proj_map.get(asset.project_id or "")
            if proj and proj.final_video_asset_id == asset.id:
                proj.final_video_asset_id = None
                if proj.status in ("completed", "qa_passed"):
                    proj.status = "blocked"
                seo = dict(proj.seo_metadata or {})
                seo["last_invalid_cleanup"] = {
                    "at": meta["archived_at"],
                    "archived_asset_id": asset.id,
                    "reasons": item["reasons"],
                }
                proj.seo_metadata = seo

            archived.append({
                "asset_id": asset.id,
                "title": item["title"],
                "project_title": item["project_title"],
                "duration_sec": item["duration_sec"],
                "reasons": item["reasons"],
                "archive_path": moved_path,
                "file_moved": file_moved,
            })

        # Also archive cancelled projects so they disappear from normal Project/Home listings
        # (source scripts, briefs, refs, and QA reports remain safely preserved in SQLite).
        cancelled_projects_archived = 0
        for p in db.query(ContentProject).filter(ContentProject.status == "cancelled").all():
            p.status = "archived"
            cancelled_projects_archived += 1

        db.add(AuditLog(
            workspace_id=workspace_id,
            actor="owner",
            action="clean_invalid_videos",
            entity_type="media_library",
            entity_id=ts,
            details={"archived_count": len(archived), "cancelled_projects_archived": cancelled_projects_archived, "error_count": len(errors)},
        ))
        db.commit()

        after = self.audit(db)
        return {
            "ok": True,
            "archived_count": len(archived),
            "archived_items": archived,
            "errors": errors,
            "counts_before": report["counts"],
            "counts": after["counts"],
            "archive_batch_dir": str(batch_dir) if archived else "",
        }

    def list_archive(self, db: Session) -> list[dict[str, Any]]:
        rows = (
            db.query(MediaAsset)
            .filter(MediaAsset.asset_type == "video", MediaAsset.asset_role == "archived")
            .order_by(MediaAsset.created_at.desc())
            .all()
        )
        proj_map = {p.id: p for p in db.query(ContentProject).all()}
        out = []
        for a in rows:
            meta = a.extra_meta or {}
            proj = proj_map.get(a.project_id or "")
            out.append({
                "id": a.id,
                "title": a.title,
                "project_id": a.project_id,
                "project_title": proj.title if proj else "",
                "provider": a.provider,
                "duration_sec": a.duration_sec,
                "size_bytes": a.size_bytes,
                "file_path": a.file_path,
                "file_exists": bool(a.file_path and Path(a.file_path).is_file()),
                "archived_at": meta.get("archived_at", ""),
                "original_path": meta.get("original_path", ""),
                "original_role": meta.get("original_role", "preview"),
                "cleanup_reasons": meta.get("cleanup_reasons", []),
                "qa_defects": meta.get("qa_defects", []),
                "qa_passed": meta.get("qa_passed"),
            })
        return out

    def restore_archived(self, db: Session, asset_id: str) -> dict[str, Any]:
        asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.asset_type == "video").first()
        if not asset or asset.asset_role != "archived":
            return {"ok": False, "error": "Archived video asset not found."}
        meta = dict(asset.extra_meta or {})
        orig_path = Path(meta.get("original_path") or "") if meta.get("original_path") else None
        cur_path = Path(asset.file_path) if asset.file_path else None
        if orig_path and cur_path and cur_path.is_file() and str(cur_path) != str(orig_path):
            orig_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(cur_path), str(orig_path))
            asset.file_path = str(orig_path)
        asset.asset_role = str(meta.get("original_role") or "preview")
        meta.pop("archived_at", None)
        asset.extra_meta = meta
        if asset.project_id:
            proj = db.query(ContentProject).filter(ContentProject.id == asset.project_id).first()
            if proj and not proj.final_video_asset_id:
                proj.final_video_asset_id = asset.id
        db.commit()
        return {"ok": True, "asset_id": asset.id, "restored_role": asset.asset_role, "file_path": asset.file_path}

    def permanent_delete_archived(self, db: Session, asset_id: str, workspace_id: str) -> dict[str, Any]:
        """Explicit permanent delete — ONLY permitted for already-archived invalid video files."""
        asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id, MediaAsset.asset_type == "video").first()
        if not asset or asset.asset_role != "archived":
            return {"ok": False, "error": "Only already-archived invalid videos can be permanently deleted."}
        p = Path(asset.file_path) if asset.file_path else None
        deleted_file = False
        if p and p.is_file():
            # Double safety guard: ensure file resides inside CAIF's archive directory
            if "archive" in str(p).lower():
                p.unlink(missing_ok=True)
                deleted_file = True
        title = asset.title
        # Detach any FK/reference on QualityReport? Keep QualityReport history intact! (video_asset_id is String or nullable)
        db.delete(asset)
        db.add(AuditLog(
            workspace_id=workspace_id,
            actor="owner",
            action="permanent_delete_archived_video",
            entity_type="media_asset",
            entity_id=asset_id,
            details={"title": title, "deleted_file": deleted_file},
        ))
        db.commit()
        return {"ok": True, "asset_id": asset_id, "deleted_file": deleted_file}
