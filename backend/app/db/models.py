"""Tables from docs/backend-design.md. Works on SQLite and PostgreSQL."""
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class Crop(Base):
    __tablename__ = "crops"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name_en: Mapped[str] = mapped_column(String(60))
    name_bn: Mapped[str] = mapped_column(String(60))
    early_slot: Mapped[int] = mapped_column(Integer)
    late_slot: Mapped[int] = mapped_column(Integer)
    length_slots: Mapped[int] = mapped_column(Integer)
    water_need: Mapped[str] = mapped_column(String(10))
    flood_tolerant: Mapped[bool] = mapped_column(Boolean, default=False)
    ph_min: Mapped[float] = mapped_column(Float)
    ph_max: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(Text)


class ClimateYear(Base):
    __tablename__ = "climate_years"
    __table_args__ = (UniqueConstraint("location", "year"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location: Mapped[str] = mapped_column(String(40))
    year: Mapped[int] = mapped_column(Integer)
    rain_mm: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(Text)


class ClimateMonth(Base):
    __tablename__ = "climate_months"
    __table_args__ = (UniqueConstraint("location", "month"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location: Mapped[str] = mapped_column(String(40))
    month: Mapped[int] = mapped_column(Integer)
    rain_mm: Mapped[float] = mapped_column(Float)
    soil_wetness: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(Text)


class Rotation(Base):
    __tablename__ = "rotations"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name_en: Mapped[str] = mapped_column(String(60))
    name_bn: Mapped[str] = mapped_column(String(60))
    crops: Mapped[list] = mapped_column(JSON)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    scores: Mapped[list["RotationScore"]] = relationship(cascade="all, delete-orphan", order_by="RotationScore.id")
    losses: Mapped[list["RotationLoss"]] = relationship(cascade="all, delete-orphan", order_by="RotationLoss.drop")


class RotationScore(Base):
    __tablename__ = "rotation_scores"
    __table_args__ = (UniqueConstraint("rotation_id", "factor"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rotation_id: Mapped[str] = mapped_column(ForeignKey("rotations.id", ondelete="CASCADE"))
    factor: Mapped[str] = mapped_column(String(10))
    value: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(10))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class RotationLoss(Base):
    __tablename__ = "rotation_losses"
    __table_args__ = (UniqueConstraint("rotation_id", "drop"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rotation_id: Mapped[str] = mapped_column(ForeignKey("rotations.id", ondelete="CASCADE"))
    drop: Mapped[int] = mapped_column(Integer)
    points: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(10))


class Plot(Base):
    __tablename__ = "plots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name_en: Mapped[str] = mapped_column(String(60))
    name_bn: Mapped[str] = mapped_column(String(60))
    area_ha: Mapped[float] = mapped_column(Float)
    land_type: Mapped[str] = mapped_column(String(12))
    outline: Mapped[list] = mapped_column(JSON)
    irrigation: Mapped[bool] = mapped_column(Boolean, default=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    soil_reports: Mapped[list["SoilReport"]] = relationship(back_populates="plot", cascade="all, delete-orphan", order_by="SoilReport.id")


class SoilReport(Base):
    __tablename__ = "soil_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plot_id: Mapped[int] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    photo_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    ph: Mapped[float | None] = mapped_column(Float, nullable=True)
    organic_carbon: Mapped[float | None] = mapped_column(Float, nullable=True)
    texture: Mapped[str | None] = mapped_column(String(20), nullable=True)
    read_by: Mapped[str] = mapped_column(String(12), default="farmer")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    plot: Mapped[Plot] = relationship(back_populates="soil_reports")


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plot_id: Mapped[int | None] = mapped_column(ForeignKey("plots.id", ondelete="SET NULL"), nullable=True)
    crops: Mapped[list] = mapped_column(JSON)
    weights: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class GuideChunk(Base):
    __tablename__ = "guide_chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_name: Mapped[str] = mapped_column(String(120))
    source_url: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(4))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(4))
    route: Mapped[str] = mapped_column(String(20))
    tools: Mapped[list] = mapped_column(JSON, default=list)
    checks: Mapped[list] = mapped_column(JSON, default=list)
    answer: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    used_llm: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class RLPolicy(Base):
    __tablename__ = "rl_policies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(20))
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    episodes: Mapped[int] = mapped_column(Integer)
    mean_reward: Mapped[float] = mapped_column(Float)
    baseline_reward: Mapped[float] = mapped_column(Float)
    file_path: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, default="Simulated results, not field results.")
