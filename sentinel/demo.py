from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field

router = APIRouter(prefix="/demo", tags=["Demo target"])

class Item(BaseModel):
    name: str = Field(min_length=1)
    quantity: int = Field(ge=1)

@router.get("/health")
def health():
    return {"status": "healthy", "service": "demo-api"}

@router.get("/users")
def users():
    return {"users": [{"id": 1, "name": "Asha"}, {"id": 2, "name": "Dev"}]}

@router.get("/users/{user_id}")
def user(user_id: int):
    if user_id not in (1, 2):
        raise HTTPException(404, "User not found")
    return {"id": user_id}

@router.post("/items", status_code=201)
def item(data: Item):
    return {"created": True, "item": data.model_dump()}

@router.get("/protected")
def protected(authorization: str | None = Header(None)):
    if authorization != "Bearer demo-token":
        raise HTTPException(401, "Unauthorized")
    return {"authorized": True}
