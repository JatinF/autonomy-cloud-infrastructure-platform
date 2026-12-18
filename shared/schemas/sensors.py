"""Realistic robotics multi-modal sensor telemetry schemas (LiDAR, IMU, GPS, Camera)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LiDARScanMetadata(BaseModel):
    frame_id: str = "lidar_top"
    point_count: int = Field(ge=0)
    range_min_m: float = Field(default=0.4, ge=0.0)
    range_max_m: float = Field(default=120.0, gt=0.0)
    intensity_mean: float = Field(default=0.5, ge=0.0, le=1.0)
    storage_uri: str = ""


class IMUMeasurement(BaseModel):
    frame_id: str = "imu_link"
    accel_x_mps2: float
    accel_y_mps2: float
    accel_z_mps2: float = 9.81
    gyro_x_radps: float = 0.0
    gyro_y_radps: float = 0.0
    gyro_z_radps: float = 0.0


class GPSFix(BaseModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    altitude_m: float = 12.0
    hdop: float = Field(default=0.8, gt=0.0)
    fix_type: Literal["NO_FIX", "2D", "3D", "RTK_FIXED"] = "RTK_FIXED"


class CameraFrameMetadata(BaseModel):
    camera_id: str = "front_rgb"
    width: int = 1920
    height: int = 1080
    fps: float = 30.0
    encoding: str = "rgb8"
    storage_uri: str = ""


class MultiModalSensorBundle(BaseModel):
    event_id: str
    vehicle_id: str
    deployment_id: str = "airport-simulation-01"
    timestamp: datetime
    lidar: LiDARScanMetadata
    imu: IMUMeasurement
    gps: GPSFix
    camera: CameraFrameMetadata
