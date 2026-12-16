from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_env: Literal["dev", "prod"] = "dev"

    ai_url: str = "http://127.0.0.1:8100"
    ai_timeout: float = 600
    product_image_dir: Path = BACKEND_DIR / "assets" / "product"

    num_options: int = 3
    # 배포 경로 (예: /park). 프록시가 이 경로를 떼지 않고 넘길 때 앱이 떼고 처리한다. 비우면 / 에서 동작
    base_path: str = ""
    # 폭주 방지 (app/core/guard.py)
    generate_limit_per_minute: int = 10  # 생성 요청 수 상한 (연타·반복 호출 대비)
    image_daily_limit: int = 100  # 하루 Vertex 이미지 호출 상한 (재시도 포함)
    data_dir: Path = BACKEND_DIR / "data" / "runs"  # 실행별 파일 (이미지·제품 사진·html_input.json)
    db_path: Path = BACKEND_DIR / "data" / "app.db"  # 사용자·세션·실행 상태 (SQLite)
    upload_dir: Path = BACKEND_DIR / "data" / "uploads"  # 입력 화면에서 올린 제품 사진
    upload_max_mb: float = 10
    upload_max_pixels: int = 40_000_000
    login_attempts_per_user: int = 10
    login_attempts_per_ip: int = 30
    login_window_minutes: float = 5

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"


settings = Settings()
