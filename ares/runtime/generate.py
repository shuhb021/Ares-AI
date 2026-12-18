import torch
from transformers import TextStreamer

from ares import config


def build_prompt(
    tokenizer, messages: list[dict], system_prompt: str | None = None
) -> str:
    if not any(m.get("role") == "system" for m in messages):
        sys_content = system_prompt if system_prompt is not None else config.DEFAULT_SYSTEM_PROMPT
        if sys_content:
            messages = [{"role": "system", "content": sys_content}] + list(messages)
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


def generate(
    model,
    tokenizer,
    messages: list[dict],
    system_prompt: str | None = None,
    logits_processor=None,
    stream: bool = False,
    **overrides,
) -> str:
    prompt = build_prompt(tokenizer, messages, system_prompt=system_prompt)
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

    kwargs = {
        "max_new_tokens": config.MAX_NEW_TOKENS,
        "temperature": config.TEMPERATURE,
        "top_p": config.TOP_P,
        "do_sample": True,
        "pad_token_id": tokenizer.pad_token_id,
    }
    kwargs.update(overrides)

    if logits_processor is not None:
        kwargs["logits_processor"] = logits_processor
    if stream:
        kwargs["streamer"] = TextStreamer(tokenizer, skip_prompt=True, skip_special_tokens=True)

    with torch.no_grad():
        out = model.generate(**inputs, **kwargs)

    return tokenizer.decode(out[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True)
