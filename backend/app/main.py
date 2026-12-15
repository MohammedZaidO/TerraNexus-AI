import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import device_router, operator_router, public_router, router
from app.api.terranode_routes import (
    terranode_device_router,
    terranode_operator_router,
    terranode_router,
)
from app.core.auth import authenticate_websocket
from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.hal.manager import robot_manager
from app.hal.serial_gateway import uno_gateway


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Seed one initial telemetry reading when booting in simulation mode
    if robot_manager.mode == "simulation":
        db = SessionLocal()
        try:
            robot_manager.poll_telemetry(db)
        finally:
            db.close()
    elif robot_manager.mode == "physical" and not robot_manager.physical.mqtt_connected:
        robot_manager.physical.try_connect_mqtt()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="TerraNexus AI — Agricultural Intelligence Platform & TerraScout X1 Safety Gateway (Tatweer Hackathon Edition 2, Al Dhafra, UAE).",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(public_router)
app.include_router(device_router)
app.include_router(router)
app.include_router(operator_router)
app.include_router(terranode_router)
app.include_router(terranode_operator_router)
app.include_router(terranode_device_router)


@app.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    user = authenticate_websocket(websocket)
    if not user:
        await websocket.close(code=1008, reason="Authentication required")
        return
    await websocket.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                status = robot_manager.active_adapter.get_status()
                tel = robot_manager.poll_telemetry(db) if status.connected else None
                await websocket.send_json(
                    {
                        "operating_mode": robot_manager.mode,
                        "connected": status.connected,
                        "status": status.model_dump(mode="json"),
                        "telemetry": tel.model_dump(mode="json") if tel else None,
                        "uno_serial": uno_gateway.get_status(),
                    }
                )
            finally:
                db.close()
            await asyncio.sleep(2.5)
    except WebSocketDisconnect:
        return
