"""Offline data audit by default. Training is opt-in and requires separately reviewed data."""

import json, sys, importlib.metadata as meta, platform, subprocess, hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from backend import evidence

cfg = json.loads((root / "configs/lora.json").read_text("utf8"))
data = json.loads((root / "datasets/lora_examples.json").read_text("utf8"))
families = {}
seen = set()
for x in data:
    assert (
        x["id"] not in seen
        and x["input"]
        and x["expected"]
        and x["task"]
        and x["review"]
    )
    assert x["evidence"] and set(x["evidence"]) <= set(evidence.BY_ID)
    assert families.setdefault(x["family"], x["split"]) == x["split"]
    seen.add(x["id"])
assert set(families.values()) == {"train", "validation", "test"}
assert all(
    x["initial_message"] not in {r["input"] for r in data}
    for x in json.loads((root / "datasets/cases.json").read_text("utf8"))
)
versions = {}
for p in ["torch", "peft", "bitsandbytes", "transformers", "trl"]:
    try:
        versions[p] = meta.version(p)
    except meta.PackageNotFoundError:
        versions[p] = None
base = root / cfg["base_dir"]
gpu = None
try:
    gpu = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
        text=True,
    ).strip()
except (OSError, subprocess.CalledProcessError):
    pass
ready = all(
    (base / name).exists() for name in ("config.json", "tokenizer.json")
) and any(base.glob("*.safetensors"))
info = dict(
    gpu=gpu,
    platform=platform.system(),
    python=platform.python_version(),
    versions=versions,
    original_weights=ready,
    splits={k: sum(r["split"] == k for r in data) for k in set(families.values())},
    tasks=len(set(x["task"] for x in data)),
    reviewed=sum(x["review"] == "professional" for x in data),
    training_executed=False,
)
print(json.dumps(info, ensure_ascii=False))
if "--train" not in sys.argv:
    sys.exit()
if not ready or info["reviewed"] != len(data) or not all(versions.values()):
    raise SystemExit("需要原始权重、独立审核标签和兼容的训练依赖，已停止")
import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

assert torch.cuda.is_available()
torch.manual_seed(cfg["seed"])
tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
model = AutoModelForCausalLM.from_pretrained(
    base,
    local_files_only=True,
    quantization_config=BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type=cfg["precision"],
        bnb_4bit_compute_dtype=torch.float16,
    ),
    device_map={"": 0},
)
model = get_peft_model(
    prepare_model_for_kbit_training(model),
    LoraConfig(
        r=cfg["rank"],
        lora_alpha=cfg["alpha"],
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "v_proj"],
    ),
)
model.train()
opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=1e-4)
train = [x for x in data if x["split"] == "train"]
for step in range(cfg["steps"]):
    x = train[step % len(train)]
    prefix = tokenizer(x["task"] + "\n" + x["input"] + "\n").input_ids
    target = tokenizer(x["expected"], add_special_tokens=False).input_ids + [
        tokenizer.eos_token_id
    ]
    assert len(prefix + target) <= cfg["max_length"]
    opt.zero_grad()
    loss = model(
        input_ids=torch.tensor([prefix + target], device="cuda"),
        labels=torch.tensor([[-100] * len(prefix) + target], device="cuda"),
    ).loss
    loss.backward()
    opt.step()
out = (
    root
    / "checkpoints"
    / ("experiment-" + hashlib.sha256(json.dumps(data).encode()).hexdigest()[:8])
)
out.mkdir(exist_ok=False)
model.save_pretrained(out)
