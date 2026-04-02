from transformers import AutoModelForCausalLM, AutoTokenizer
import os

MODEL_DIR = "/home/harsh/codes/marketing/models/qwen2.5-3b"
MODEL_NAME = "Qwen/Qwen2.5-3B"

def download_model():
    os.makedirs(MODEL_DIR, exist_ok=True)
    print(f"Downloading {MODEL_NAME} to {MODEL_DIR}...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, cache_dir=MODEL_DIR)
    model = AutoModelForCausalLM.from_pretrained(MODEL_NAME, cache_dir=MODEL_DIR)
    tokenizer.save_pretrained(MODEL_DIR)
    model.save_pretrained(MODEL_DIR)
    print("Download complete!")

def generate(prompt: str) -> str:
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
    model = AutoModelForCausalLM.from_pretrained(MODEL_DIR)
    messages = [{"role": "user", "content": prompt}]
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer([text], return_tensors="pt")
    outputs = model.generate(**inputs, max_new_tokens=100)
    return tokenizer.decode(outputs[0], skip_special_tokens=True)

if __name__ == "__main__":
    download_model()
    print("\nTesting...")
    print(generate("Say hello in 5 words"))
