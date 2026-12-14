from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "TerraNexus AI"
    app_version: str = "1.0.0"
    database_url: str = "sqlite:///./terranexus.db"

    # Robot defaults
    default_robot_id: str = "terrascout-x1"
    default_operating_mode: str = "simulation"  # "simulation" | "physical"

    # MQTT (used in physical mode when configured)
    mqtt_broker_host: str = "localhost"
    mqtt_broker_port: int = 1883
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_topic_prefix: str = "terranexus/v1/robots"

    # Safety gateway limits
    max_speed_limit: float = 0.85
    obstacle_stop_distance_cm: float = 35.0
    max_pump_runtime_seconds: int = 300
    max_pump_volume_liters: float = 150.0
    stale_telemetry_seconds: int = 30
    command_default_ttl_seconds: int = 15

    # Optional open-weight LLM (OpenAI-compatible endpoint such as Ollama / vLLM)
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "llama3.1:8b"

    # Authentication & device security (configure via environment variables; never commit real secrets)
    auth_secret_key: str = ""
    auth_token_ttl_hours: int = 12
    operator_username: str = "operator"
    operator_password: str = ""
    viewer_username: str = "viewer"
    viewer_password: str = ""
    robot_device_token: str = ""
    esp32_cam_local_token: str = ""

    # CORS
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"


settings = Settings()
