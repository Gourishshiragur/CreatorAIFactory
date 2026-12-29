# Character Factory — Final Animation & Persistence Acceptance Report

**Project:** `D:\projects\CreatorAIFactory`  
**Budget:** ₹0 (100% local Blender 5.3.1 Eevee + CC0 MakeHuman/MPFB2 + cached Gemini Hindi WAVs)  
**D: Free Disk Space:** `156.12 GB` (all assets strictly inside `D:\projects\CreatorAIFactory\`)  
**Permanent Character IDs:** `rish_father` (`Rish (Indian Father, 35)`) · `ved_son` (`Ved (Indian Boy, 2, Autistic)`)  
**Models Rebuilt:** **No** — existing `.blend` models, `*_v1_backup.blend` backups, DB IDs, and unrelated videos preserved untouched.

---

## 1. Seven Skeletal Animation & Physical Interaction Tests

All 7 videos were encoded at `480×640 @ 12 fps`, `2.0 s`, passed full FFmpeg stream decode (`decode_ok: true`, zero errors), passed `is_static_slideshow: false`, and were **visually inspected across 5-frame contact sheets** (`f=1, 6, 12, 18, 24` extracted directly from each encoded `.mp4`) — **not** graded from FFprobe or motion scores alone.

| # | Test | Video & Sheet | Size | Motion | Telemetry (Frames 1 / 6 / 12 / 18 / 24) | Honest Grade | Visual Audit & Notes |
| :--- | :--- | :--- | :---: | :---: | :--- | :---: | :--- |
| 1 | Rish Walk | `media/characters/animation_tests/test_01_rish_walk.mp4` (`test_01_rish_walk_sheet.png`) | `58,374 B` | `71.3` | Original non-IK walk cycle | **PARTIAL** | Clean anatomy, beard, relaxed curved fingers, grounded stride (`f=1,6,12,18`), **but** Rish exits partially off the left edge of frame on `f=24` (camera framing too tight). |
| 2 | Rish Sit Chair | `media/characters/animation_tests/test_02_rish_sit_chair.mp4` (`test_02_rish_sit_chair_sheet.png`) | `34,660 B` | `11.5` | `min_foot_z_m`: `0.0536` / `0.0535` / `0.0535` / `0.0535` / `0.0535` | **PASS** | Smooth standing→seated transition, straight shins, forward-facing flat shoes planted on floor across all 5 frames (`COPY_ROTATION` matched to `-151.5°` MPFB2 rest orientation), hands resting cleanly on thighs. |
| 3 | Rish Pickup Object | `media/characters/animation_tests/test_03_rish_pickup_object.mp4` (`test_03_rish_pickup_object_sheet.png`) | `53,337 B` | `29.3` | `min_foot_z_m`: `0.0386` / `0.0047` / `0.0010` / `0.0067` / `0.0386`<br>`hand_to_block_m`: `0.9445` / `0.6169` / `0.0776` / `0.0776` / `0.0776` | **PASS** | Block sits flat on floor (`f=1,6`), Rish crouches with floor-pinned foot IK (`>= 0.001 m`), grips block (`0.0776 m` palm-to-center = half of `0.14 m` cube), lifts & carries standing (`f=12,18,24`) with zero mid-air float. Minor note: heels lift softly onto toes during deepest squat (`f=12`). |
| 4 | Rish Hold Ved Hand | `media/characters/animation_tests/test_04_rish_hold_ved_hand.mp4` (`test_04_rish_hold_ved_hand_sheet.png`) | `48,815 B` | `19.9` | `hand_to_hand_m`: `0.0124` / `0.0140` / `0.0128` / `0.0126` / `0.0142`<br>`rish_min_foot_z_m`: `0.0425` (all)<br>`ved_min_foot_z_m`: `0.0213–0.0329` | **PASS (with biomechanics note)** | Genuine palm-to-palm hand contact (`1.24–1.42 cm`) across all 5 frames while walking forward together; straight shins, flat forward-facing shoes, sweet natural toddler smile. **Note:** Rish walks in a wide bent-knee crouch stance to match Ved's `0.65 m` height without spine-only stooping. |
| 5 | Rish Hug Ved | `media/characters/animation_tests/test_05_rish_hug_ved.mp4` (`test_05_rish_hug_ved_sheet.png`) | `40,066 B` | `11.5` | `rish_min_foot_z_m`: `0.0584–0.0585`<br>`rish_wristL/R_to_ved_back_m`: `0.7977` / `0.5891` / `0.1684` / `0.0860` / `0.0860` | **PARTIAL** | Uncropped head across all 5 frames, smooth kneel to ground, both arms wrap around Ved's back (`8.6 cm` from midline = embracing torso cleanly) with closed-eye smiles. **Defect:** Ved stands very close between/against Rish's inner knees on `f=18,24` (tight knee-to-body proximity/minor cloth contact), and `f=1` still shows mild rest-ankle tilt. |
| 6 | Ved Walk & Play Toy | `media/characters/animation_tests/test_06_ved_walk_play_toy.mp4` (`test_06_ved_walk_play_toy_sheet.png`) | `38,748 B` | `20.8` | `ved_min_foot_z_m`: `0.0149` / `0.0219` / `0.0036` / `0.0034` / `0.0149`<br>`hand_to_car_m`: `0.4551` / `0.3643` / `0.2308` / `0.0776` / `0.0776` | **PASS** | Multi-part wooden toy car (beveled yellow chassis, red cabin, 4 rubber wheels + silver hubs) rests flat on ground (`f=1,6`), Ved crouches beside it (`f=12`), lifts & carries firmly in right hand (`f=18,24`, zero float) with natural toddler smile. Minor note: subtle inward knee flex on deepest crouch (`f=12`). |
| 7 | Rish & Ved Outdoors | `media/characters/animation_tests/test_07_rish_ved_outdoors.mp4` (`test_07_rish_ved_outdoors_sheet.png`) | `50,008 B` | `32.3` | `hand_to_hand_m`: `0.0048` / `0.0050` / `0.0052` / `0.0048` / `0.0048`<br>`rish_min_foot_z_m`: `0.0645` (all)<br>`ved_min_foot_z_m`: `0.0499–0.0569` | **PASS (with biomechanics note)** | Upgraded sunlit park (textured sandstone walkway + curbs, slatted wooden park bench with iron legs/armrests, multi-cluster leafy trees with forked branches, hedges, dappled grass, golden shadows). Palm-to-palm hand contact (`0.48–0.52 cm`) across all 5 frames; flat shoes seated cleanly above `Park_Path` (`z=0.024 m`). **Note:** wide bent-knee crouch-walk on Rish + slightly blocky trunk fork seam on `ParkTree_L1`. |

**Overall Animation Test Tally:** **5 PASS** (`02, 03, 04*, 06, 07*`) · **2 PARTIAL** (`01, 05`) · **0 FAIL**  
*\*Passes contact/grounding/straight-shin checks with noted wide crouch-walk biomechanics.*

---

## 2. Repaired `lantern_rain_animated_short_hindi.mp4`

- **Path:** `D:\projects\CreatorAIFactory\media\videos\lantern_rain_animated_short_hindi.mp4`
- **Project / Asset IDs Preserved:** `ef603f73-03e1-486d-8e3a-7fe719493d79` / `ffa95fe6-5124-48e5-952b-7dfe12652387`
- **Size:** `5,231,289 B` (`5.23 MB`, replaced corrupted `1.57 MB` truncated file)
- **FFprobe:** `ok: true`, `30.167 s` video / `30.163 s` audio (`0.004 s` delta), `720×1280 @ 24 fps`, `h264 / aac`, `44.1 kHz`
- **Full Stream Decode (`ffmpeg -v error -f null -`):** **`DECODE_EXIT=0`** (zero errors)
- **Temporal Motion:** `motion_score = 37.4` (`SUBTLE_MOTION`, `is_static_slideshow: false`), `qa_score = 100.0`
- **5-Frame Contact Sheet:** `storage/tmp/lantern_rain_multiframe.png` inspected — all 5 shots decode cleanly with rain, lantern glow, dynamic camera framing, and expressions.
- **Status:** **PARTIAL (playback/sync PASS; subtitle shaping defect open)** — PIL renders Hindi conjuncts without HarfBuzz/`raqm` (`बारिश`→`बारशि`, `क्यों`→`क्यो्`, `किसी`→`कसी`, `क्योंकि`→`कयोकि`).

---

## 3. All 8 Permanent Character Assets (`rish_father` & `ved_son` × 4 Styles)

Verified via `scripts/character_factory/audit_blender_assets.py` + disk manifest check:

| Character | Style | `.blend` | `_v1_backup` | `.glb` | Turntable | Renders / 2D Layers | Audit |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `rish_father` | `realistic_3d` | `3.87 MB` | yes | yes | yes | `7 PNGs` | `ok: true` (`38,322` verts, `163` bones, `41` shape-keys, `0.0414 m` mouth) |
| `rish_father` | `stylised_3d` | `3.86 MB` | yes | yes | yes | `7 PNGs` | `ok: true` |
| `rish_father` | `clay_3d` | `3.87 MB` | yes | yes | yes | `7 PNGs` | `ok: true` |
| `rish_father` | `cartoon_2d` | `3.86 MB` | yes | yes | n/a | `8 PNGs` + `11` layers | `ok: true` (viseme camera fixed) |
| `ved_son` | `realistic_3d` | `3.21 MB` | yes | yes | yes | `7 PNGs` | `ok: true` (`30,538` verts, `163` bones, `43` shape-keys, `0.0414 m` mouth) |
| `ved_son` | `stylised_3d` | `3.20 MB` | yes | yes | yes | `7 PNGs` | `ok: true` |
| `ved_son` | `clay_3d` | `3.20 MB` | yes | yes | yes | `7 PNGs` | `ok: true` |
| `ved_son` | `cartoon_2d` | `3.20 MB` | yes | yes | n/a | `8 PNGs` + `11` layers | `ok: true` (viseme camera fixed) |

---

## 4. Application Restart Persistence & Automated Tests

- **Character Library Restart Persistence:** **PASS** — stopped previous daemon (`task-5513`), started fresh uvicorn daemon (`task-5805`), verified `GET http://127.0.0.1:8000/api/characters/library` returns `rish_father` (`4/4 ok`) and `ved_son` (`4/4 ok`).
- **Relevant Character/Animation Pytest Suite:** **PASS** — `test_animation_studio_shorts.py`, `test_gates_adaptive_and_voice.py`, `test_hybrid_animation_router.py`, `test_cinematic_lighting_and_stack.py` → **`14 passed in 10.81s`**.

---

## 5. Honest Outstanding Defects (Not Hidden)

1. **`test_01_rish_walk`**: Rish clips partially off the left frame edge at `f=24`.
2. **`test_05_rish_hug_ved`**: Tight knee-to-body proximity on `f=18,24`; mild rest-ankle tilt on `f=1`.
3. **`test_04` / `test_07` crouch-walk posture**: Wide bent-knee crouch used continuously so Rish's `1.82 m` frame comfortably reaches Ved's `0.65 m` height without torso-only stooping.
4. **`lantern_rain_animated_short_hindi.mp4` Devanagari shaping**: PIL FreeType text shaping lacks HarfBuzz/`raqm` (`बारशि`, `क्यो्`, `कसी`, `कयोकि`). Fixable via FFmpeg `libass` / `raqm` burn-in.
5. **Visual craft notes**: CC0 `short01` hair is flatter than the reference illustration; minor left-ankle poke-through dot on Rish's `male_casualsuit01`; thick Freestyle lines & mild 8-sample grain on `cartoon_2d`; smooth waist split rather than hard trouser seam on `stylised_3d`/`clay_3d`/`cartoon_2d`; slightly blocky trunk fork seam on `ParkTree_L1`.
6. **Pre-existing unrelated test failure**: `backend/tests/test_major_upgrade.py::test_all_24_modules_have_valid_lessons_a_to_g_and_real_caif_refs` (missing `backend/app/orchestration/graph.py` ref in Academy lesson `m19-l02-langgraph-checkpoints-hitl`).
