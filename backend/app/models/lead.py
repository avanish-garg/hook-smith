from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field, EmailStr
from bson import ObjectId


# Helper to convert MongoDB ObjectId to string for JSON serialization
class PyObjectId(ObjectId):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v, handler=None):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type, handler):
        from pydantic_core import core_schema
        return core_schema.json_or_python_schema(
            json_schema=core_schema.str_schema(),
            python_schema=core_schema.is_instance_schema(ObjectId),
            serialization=core_schema.plain_serializer_function_ser_schema(str),
        )


# ==========================================
# Enrichment Models
# ==========================================
class EnrichmentInput(BaseModel):
    name: str = Field(..., examples=["John Doe"])
    email: EmailStr = Field(..., examples=["john@company.com"])
    company: str = Field(..., examples=["Acme Inc"])


class EnrichmentOutput(BaseModel):
    linkedin_url: Optional[str] = Field(None, examples=["https://linkedin.com/in/johndoe"])
    company_size: Optional[str] = Field(None, examples=["50-200"])
    industry: Optional[str] = Field(None, examples=["Information Technology"])


# ==========================================
# Intent Classification Models
# ==========================================
class ClassificationInput(BaseModel):
    message: str = Field(..., examples=["I am interested in your software services and custom automation pricing."])


class ClassificationOutput(BaseModel):
    intent: str = Field(..., examples=["sales_enquiry"])
    confidence: float = Field(..., examples=[0.92])


# ==========================================
# Complete Lead Data Models (Stored in DB)
# ==========================================
class LeadCreate(BaseModel):
    name: str
    email: EmailStr
    company: str
    message: Optional[str] = None
    linkedin_url: Optional[str] = None
    company_size: Optional[str] = None
    industry: Optional[str] = None
    intent: Optional[str] = None
    confidence: Optional[float] = None


class LeadDB(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    name: str
    email: str
    company: str
    message: Optional[str] = None
    linkedin_url: Optional[str] = None
    company_size: Optional[str] = None
    industry: Optional[str] = None
    intent: Optional[str] = None
    confidence: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = {
        "populate_by_name": True,
        "arbitrary_types_allowed": True,
        "json_encoders": {ObjectId: str},
    }
