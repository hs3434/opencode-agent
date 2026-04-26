from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine


class Base(DeclarativeBase):
    pass


def utcnow():
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    external_id = Column(String(255), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    recommendations = relationship("Recommendation", back_populates="customer")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    session_id = Column(String(255), nullable=False)
    customer_id = Column(String(36), ForeignKey("customers.id"), nullable=False)
    occupation = Column(Text, nullable=False)
    income_source = Column(Text, nullable=False)
    cost_structure = Column(Text, nullable=False)
    concerns = Column(Text, nullable=False)
    risk_profile = Column(Text, nullable=False)
    direct_hedges = Column(Text, nullable=False)
    indirect_hedges = Column(Text, nullable=False)
    overall_recommendation = Column(Text, nullable=False)
    hedge_reasoning = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    customer = relationship("Customer", back_populates="recommendations")


class CustomerModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    external_id: str
    created_at: datetime


class RecommendationModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    customer_id: str
    occupation: str
    income_source: str
    cost_structure: str
    concerns: str
    risk_profile: str
    direct_hedges: str
    indirect_hedges: str
    overall_recommendation: str
    hedge_reasoning: str
    created_at: datetime


class CreateRecommendationRequest(BaseModel):
    session_id: str
    customer_id: str
    occupation: str
    income_source: str
    cost_structure: str
    concerns: str
    risk_profile: str
    direct_hedges: str
    indirect_hedges: str
    overall_recommendation: str
    hedge_reasoning: str


DATABASE_URL = "sqlite+aiosqlite:///./data/recommendations.db"


class Database:
    def __init__(self, database_url: str = DATABASE_URL):
        self.engine = create_async_engine(database_url, echo=False)
        self.session_factory = sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )

    async def create_tables(self):
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def get_session(self) -> AsyncSession:
        return self.session_factory()

    async def close(self):
        await self.engine.dispose()


db = Database()
