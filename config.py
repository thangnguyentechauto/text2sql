from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "deepseek-r1:7b"
    ollama_timeout: int = 120

    chroma_persist_dir: str = "./chroma_db"

    excel_path: str = "./examples/few_shot_examples.xlsx"
    top_k_examples: int = 3

    app_host: str = "0.0.0.0"
    app_port: int = 8000

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
