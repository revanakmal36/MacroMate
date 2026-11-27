from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
import re

MealType = Literal["breakfast","lunch","dinner","snack"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Login(Model):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    @field_validator("email")
    @classmethod
    def email_format(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Alamat email tidak valid")
        return value


class Register(Login):
    gender: Literal["male","female"]
    birth_date: date
    disclaimer: Literal[True]


class Refresh(Model):
    refresh_token: str = Field(max_length=2048)


class Biometrics(Model):
    weight_kg: float = Field(ge=25,le=300)
    height_cm: float = Field(ge=100,le=250)
    activity_level: Literal["sedentary","light","moderate","heavy","very_heavy"]
    goal_type: Literal["maintain","lose","gain"]
    macro_mode: Literal["general","active"]


class ProfileEdit(Biometrics):
    display_name: str = Field(max_length=100)
    birth_date: date
    gender: Literal["male","female"]


class Density(Model):
    calories: float = Field(ge=0,le=1000)
    carbs_g: float = Field(ge=0,le=100)
    protein_g: float = Field(ge=0,le=100)
    fat_g: float = Field(ge=0,le=100)


class CatalogDensity(Density):
    fiber_g: float | None = Field(default=None,ge=0,le=100)


class Food(CatalogDensity):
    name: str = Field(min_length=1,max_length=100)


class Portion(Model):
    food_id: str | None = Field(default=None,max_length=100)
    candidate: int | None = Field(default=None,ge=0,lt=24)
    weight_g: float = Field(gt=0,le=3000)
    cooking_method: str = Field(default="",max_length=60)


class Meal(Model):
    request_id: str | None = Field(default=None,min_length=8,max_length=128)
    meal_type: MealType
    logged_date: date
    items: list[Portion] = Field(min_length=1,max_length=40)


class PhotoDensity(Density):
    fiber_g: float = Field(ge=0, le=100)


class Detection(Model):
    per_100g: PhotoDensity
    search_en: str = Field(default="",max_length=100)
    item_name: str = Field(min_length=1,max_length=100)
    cooking_method: str = Field(max_length=60)
    weight_g: float = Field(gt=0,le=3000)
    optional: bool


class VisionResult(Model):
    items: list[Detection] = Field(max_length=24)


class ReminderSettings(Model):
    enabled: bool
    at_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
