from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, Integer, String, Float, create_engine, select
from sqlalchemy.orm import sessionmaker, Session, declarative_base

# ---- SQLite (file) ----
DATABASE_URL = "sqlite:///./devices.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ---- FastAPI app ----
app = FastAPI(title="Device API (SQLite)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

# ---- SQLAlchemy model ----
class Device(Base):
    __tablename__ = "devices"
    id = Column(Integer, primary_key=True, index=True)
    deviceId = Column(String, unique=True, index=True, nullable=False)
    battery_percentage = Column(Float, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    speed = Column(Float, nullable=False)
    status = Column(String, nullable=False)

Base.metadata.create_all(bind=engine)

# ---- Pydantic schemas ----
class DeviceCreate(BaseModel):
    deviceId: str
    battery_percentage: float
    latitude: float
    longitude: float
    speed: float
    status: str

class DeviceOut(DeviceCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)  # Pydantic v2: allow ORM objects

# ---- DB session dependency ----
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---- Endpoints ----
@app.get("/", tags=["health"])
def root():
    return {"ok": True, "message": "Device API is running"}

# Create
@app.post("/devices", response_model=DeviceOut, status_code=status.HTTP_201_CREATED, tags=["devices"])
def create_device(payload: DeviceCreate, db: Session = Depends(get_db)):
    exists = db.execute(select(Device).where(Device.deviceId == payload.deviceId)).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="deviceId already exists")
    d = Device(**payload.model_dump())
    db.add(d)
    db.commit()
    db.refresh(d)
    return d

# Read all (with metadata)
@app.get("/devices", tags=["devices"])
def list_devices(limit: int = 100, offset: int = 0, db: Session = Depends(get_db)):
    rows = db.execute(select(Device).offset(offset).limit(limit)).scalars().all()
    return {"count": len(rows), "items": rows}

# Read one
@app.get("/devices/{device_id}", response_model=DeviceOut, tags=["devices"])
def get_device(device_id: str, db: Session = Depends(get_db)):
    d = db.execute(select(Device).where(Device.deviceId == device_id)).scalar_one_or_none()
    if not d:
        raise HTTPException(status_code=404, detail="Device not found")
    return d
