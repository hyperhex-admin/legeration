from huggingface_hub import hf_hub_download
from llama_cpp import Llama
import os

MODEL_DIR = "/home/harsh/codes/marketing/models"
MODEL_REPO = "Qwen/Qwen2.5-3B-Instruct-GGUF"
MODEL_FILE = "qwen2.5-3b-instruct-q5_k_m.gguf"

def download_model():
    os.makedirs(MODEL_DIR, exist_ok=True)
    print(f"Downloading {MODEL_FILE}...")
    path = hf_hub_download(repo_id=MODEL_REPO, filename=MODEL_FILE, local_dir=MODEL_DIR)
    print(f"Saved to: {path}")
    return path

def generate(prompt: str, model_path: str) -> str:
    llm = Llama(model_path=model_path, n_ctx=2048, n_threads=4)
    response = llm.create_chat_completion(
        messages=[{"role": "user", "content": prompt}]
    )
    return response["choices"][0]["message"]["content"]

if __name__ == "__main__":
    model_path = os.path.join(MODEL_DIR, MODEL_FILE)
    
    if not os.path.exists(model_path):
        model_path = download_model()
    
    print("\nTesting...")
    result = generate("Say hello in 5 words", model_path)
    print(result)
