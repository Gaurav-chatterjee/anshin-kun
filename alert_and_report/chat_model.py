import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_PATH = "../models/LFM2.5-1.2B-Instruct"

_modelc = None
_tokenizerc = None
_device = "cpu"


def load_lfm_model():
    global _modelc, _tokenizerc

    if _modelc is None or _tokenizerc is None:
        print("Loading LFM model...")

        _tokenizerc = AutoTokenizer.from_pretrained(
            MODEL_PATH,
            local_files_only=True
        )

        _modelc = AutoModelForCausalLM.from_pretrained(
            MODEL_PATH,
            torch_dtype=torch.float32,
            local_files_only=True
        ).to(_device)

        _modelc.eval()

        print("LFM model loaded successfully.")

    return _modelc, _tokenizerc


def generate_lfm_chat_response(
    messages,
    temperature=0.2,
    top_k=80,
    repetition_penalty=1.05,
    max_new_tokens=256
):
    """Accept a full messages list (system / few-shot / user turns) and generate a response."""
    modelc, tokenizerc = load_lfm_model()

    input_ids = tokenizerc.apply_chat_template(
        messages,
        add_generation_prompt=True,
        return_tensors="pt",
        tokenize=True
    )["input_ids"].to(_device)

    with torch.no_grad():
        output = modelc.generate(
            input_ids,
            do_sample=True,
            temperature=temperature,
            top_k=top_k,
            repetition_penalty=repetition_penalty,
            max_new_tokens=max_new_tokens
        )

    response = tokenizerc.decode(
        output[0][input_ids.shape[1]:],
        skip_special_tokens=True
    )

    return response.strip()


def generate_lfm_response(
    user_message,
    system_prompt,
    temperature=0.2,
    top_k=80,
    repetition_penalty=1.05,
    max_new_tokens=128
):
    modelc, tokenizerc = load_lfm_model()

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message}
    ]

    input_ids = tokenizerc.apply_chat_template(
        messages,
        add_generation_prompt=True,
        return_tensors="pt",
        tokenize=True
    )["input_ids"].to(_device)

    with torch.no_grad():
        output = modelc.generate(
            input_ids,
            do_sample=True,
            temperature=temperature,
            top_k=top_k,
            repetition_penalty=repetition_penalty,
            max_new_tokens=max_new_tokens
        )

    response = tokenizerc.decode(
        output[0][input_ids.shape[1]:],
        skip_special_tokens=True
    )

    return response.strip()