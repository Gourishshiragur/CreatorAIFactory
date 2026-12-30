import json
from pathlib import Path

from app.services.kaggle_batch_runner import get_kaggle_status, prepare_kaggle_bundle


def test_kaggle_status_never_leaks_key():
    st = get_kaggle_status()
    assert st["ok"] is True
    assert st["zero_budget_enforced"] is True
    assert st["notebook_exists"] is True
    assert "key" not in str(st.get("username_preview", "")).lower()


def test_prepare_kaggle_bundle_builds_private_gpu_kernel(tmp_path: Path):
    ref = tmp_path / "s03_2d.jpg"
    ref.write_bytes(b"jpgbytes")
    pack = {
        "scenes": [
            {
                "scene_index": 3,
                "reference_image": "refs/s03_2d.jpg",
                "prompt": "rainy night anime scene",
                "output_filename": "s03_a.mp4",
            }
        ]
    }
    res = prepare_kaggle_bundle(
        work_dir=tmp_path / "job",
        username="demo-user",
        slug_base="Father Autism V2!",
        prompt_pack=pack,
        reference_images=[ref],
        model_choice="wan22",
    )
    assert res["ok"] is True
    kmeta = json.loads((Path(res["kernel_dir"]) / "kernel-metadata.json").read_text(encoding="utf-8"))
    assert kmeta["is_private"] is True
    assert kmeta["enable_gpu"] is True
    assert kmeta["dataset_sources"] == ["demo-user/father-autism-v2-data"]
    dmeta = json.loads((Path(res["dataset_dir"]) / "dataset-metadata.json").read_text(encoding="utf-8"))
    assert dmeta["id"] == "demo-user/father-autism-v2-data"
    nb = json.loads((Path(res["kernel_dir"]) / "caif_batch_worker.ipynb").read_text(encoding="utf-8"))
    # Strictly batch mode only (tunnel cell 5 stripped for Kaggle ToS safety)
    assert len(nb["cells"]) == 5
