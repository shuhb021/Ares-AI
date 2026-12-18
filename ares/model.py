import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

from ares import config


def _quant_config():
    return BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )


def load_tokenizer(model_id: str | None = None):
    target_id = model_id or config.BASE_MODEL
    try:
        tok = AutoTokenizer.from_pretrained(target_id, local_files_only=True)
    except Exception:
        tok = AutoTokenizer.from_pretrained(target_id)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    return tok


def load_model(
    model_id: str | None = None,
    mode: str | None = None,
    adapter: str | None = None,
    device: str | None = None,
):
    model_id = model_id or config.BASE_MODEL
    mode = mode or config.LOAD_MODE
    target_device = device or config.DEVICE

    if target_device == "cpu":
        kwargs = {"dtype": torch.float32, "device_map": "cpu"}
    else:
        kwargs = {"dtype": torch.bfloat16, "device_map": "auto"}
        if mode == "4bit":
            kwargs["quantization_config"] = _quant_config()

    try:
        model = AutoModelForCausalLM.from_pretrained(model_id, local_files_only=True, **kwargs)
    except Exception:
        model = AutoModelForCausalLM.from_pretrained(model_id, **kwargs)

    if adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, adapter)

    model.eval()
    return model


def load(
    model_id: str | None = None,
    mode: str | None = None,
    adapter: str | None = None,
    device: str | None = None,
):
    return load_model(model_id, mode, adapter, device), load_tokenizer(model_id)


def describe(model) -> str:
    cfg = model.config
    n_params = sum(p.numel() for p in model.parameters())
    lines = [
        f"model_type      {cfg.model_type}",
        f"parameters      {n_params / 1e9:.2f}B",
        f"layers          {cfg.num_hidden_layers}",
        f"hidden_size     {cfg.hidden_size}",
        f"attn heads      {cfg.num_attention_heads} (kv: {cfg.num_key_value_heads})",
        f"head_dim        {cfg.hidden_size // cfg.num_attention_heads}",
        f"intermediate    {cfg.intermediate_size}",
        f"vocab_size      {cfg.vocab_size}",
        f"max_pos_emb     {cfg.max_position_embeddings}",
        f"rope_theta      {getattr(cfg, 'rope_theta', 'n/a')}",
        f"dtype           {next(model.parameters()).dtype}",
        f"device          {next(model.parameters()).device}",
    ]
    return "\n".join(lines)
