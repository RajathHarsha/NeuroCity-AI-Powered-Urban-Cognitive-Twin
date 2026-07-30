from pydantic import BaseModel, EmailStr

class LoginSchema(BaseModel):
    email: EmailStr
    password: str

class RefreshSchema(BaseModel):
    refresh_token: str

class PatchMeSchema(BaseModel):
    full_name: str | None = None
    city_code: str | None = None