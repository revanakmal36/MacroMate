from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
import re

MealType = Literal["breakfast", "lunch", "dinner", "snack"]

COMMON_PASSWORDS = {
    "password123!", "qwerty123!", "admin12345!", "1234567890a!",
    "macromate123!", "vibefuel123!", "indonesia123!", "rahasia123!",
}


def validate_strong_password(value: str, email: str | None = None) -> str:
    if len(value) < 10:
        raise ValueError("Kata sandi minimal 10 karakter.")
    if not re.search(r"[a-z]", value):
        raise ValueError("Kata sandi harus mengandung huruf kecil.")
    if not re.search(r"[A-Z]", value):
        raise ValueError("Kata sandi harus mengandung huruf kapital.")
    if not re.search(r"\d", value):
        raise ValueError("Kata sandi harus mengandung angka.")
    if not re.search(r"[^A-Za-z0-9]", value):
        raise ValueError("Kata sandi harus mengandung simbol (contoh: !@#$%).")
    if value.lower() in COMMON_PASSWORDS:
        raise ValueError("Kata sandi terlalu umum. Gunakan kombinasi yang lebih unik.")
    if email:
        local = email.split("@", 1)[0].lower()
        if len(local) >= 4 and local in value.lower():
            raise ValueError("Kata sandi tidak boleh mengandung bagian dari alamat email.")
    return value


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
    gender: Literal["male", "female"]
    birth_date: date
    disclaimer: Literal[True]

    @field_validator("password")
    @classmethod
    def strong_password(cls, value, info):
        return validate_strong_password(value, info.data.get("email"))


class ChangePassword(Model):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    @field_validator("new_password")
    @classmethod
    def strong_new_password(cls, value):
        return validate_strong_password(value)


class Refresh(Model):
    refresh_token: str = Field(max_length=2048)


class Biometrics(Model):
    weight_kg: float = Field(ge=25, le=300)
    height_cm: float = Field(ge=100, le=250)
    activity_level: Literal["sedentary", "light", "moderate", "heavy", "very_heavy"]
    goal_type: Literal["maintain", "lose", "gain"]
    macro_mode: Literal["general", "active"]
    target_weight_kg: float | None = Field(default=None, ge=25, le=300)


class ProfileEdit(Biometrics):
    display_name: str = Field(max_length=100)
    birth_date: date
    gender: Literal["male", "female"]


class Density(Model):
    calories: float = Field(ge=0, le=1000)
    carbs_g: float = Field(ge=0, le=100)
    protein_g: float = Field(ge=0, le=100)
    fat_g: float = Field(ge=0, le=100)


class CatalogDensity(Density):
    fiber_g: float | None = Field(default=None, ge=0, le=100)
    sugar_g: float | None = Field(default=None, ge=0, le=100)
    sodium_mg: float | None = Field(default=None, ge=0, le=100000)
    magnesium_mg: float | None = Field(default=None, ge=0, le=5000)
    potassium_mg: float | None = Field(default=None, ge=0, le=20000)
    calcium_mg: float | None = Field(default=None, ge=0, le=10000)
    iron_mg: float | None = Field(default=None, ge=0, le=500)
    vitamin_d_mcg: float | None = Field(default=None, ge=0, le=500)
    vitamin_c_mg: float | None = Field(default=None, ge=0, le=5000)
    vitamin_b12_mcg: float | None = Field(default=None, ge=0, le=1000)


class Food(CatalogDensity):
    name: str = Field(min_length=1, max_length=100)


class Portion(Model):
    food_id: str | None = Field(default=None, max_length=100)
    candidate: int | None = Field(default=None, ge=0, lt=24)
    weight_g: float = Field(gt=0, le=3000)
    cooking_method: str = Field(default="", max_length=60)


class Meal(Model):
    request_id: str | None = Field(default=None, min_length=8, max_length=128)
    meal_type: MealType
    logged_date: date
    items: list[Portion] = Field(min_length=1, max_length=40)


class QuickMeal(Model):
    request_id: str | None = Field(default=None, min_length=8, max_length=128)
    meal_type: MealType
    logged_date: date
    item_name: str = Field(min_length=1, max_length=100)
    calories: float = Field(gt=0, le=5000)
    carbs_g: float = Field(default=0, ge=0, le=1000)
    protein_g: float = Field(default=0, ge=0, le=500)
    fat_g: float = Field(default=0, ge=0, le=500)
    fiber_g: float | None = Field(default=None, ge=0, le=200)


class PresetMealCreate(Model):
    request_id: str | None = Field(default=None, min_length=8, max_length=128)
    preset_id: str = Field(min_length=1, max_length=80)
    meal_type: MealType
    logged_date: date
    multiplier: float = Field(default=1.0, ge=0.25, le=3.0)


class CopyYesterdayMeal(Model):
    target_date: date
    meal_type: MealType


class DuplicateMeal(Model):
    logged_date: date | None = None
    meal_type: MealType | None = None


class WaterEntry(Model):
    amount_ml: int = Field(gt=0, le=3000)
    logged_date: date | None = None


class TemplateItem(Model):
    food_id: str = Field(min_length=1, max_length=100)
    weight_g: float = Field(gt=0, le=3000)
    cooking_method: str = Field(default="", max_length=60)


class MealTemplateCreate(Model):
    name: str = Field(min_length=1, max_length=80)
    meal_type: MealType
    items: list[TemplateItem] = Field(min_length=1, max_length=25)


class PhotoDensity(Density):
    fiber_g: float = Field(ge=0, le=100)
    sugar_g: float | None = Field(default=None, ge=0, le=100)
    sodium_mg: float | None = Field(default=None, ge=0, le=100000)
    magnesium_mg: float | None = Field(default=None, ge=0, le=5000)
    potassium_mg: float | None = Field(default=None, ge=0, le=20000)
    calcium_mg: float | None = Field(default=None, ge=0, le=10000)
    iron_mg: float | None = Field(default=None, ge=0, le=500)
    vitamin_d_mcg: float | None = Field(default=None, ge=0, le=500)
    vitamin_c_mg: float | None = Field(default=None, ge=0, le=5000)
    vitamin_b12_mcg: float | None = Field(default=None, ge=0, le=1000)


class Detection(Model):
    per_100g: PhotoDensity
    search_en: str = Field(default="", max_length=100)
    item_name: str = Field(min_length=1, max_length=100)
    cooking_method: str = Field(max_length=60)
    weight_g: float = Field(gt=0, le=3000)
    optional: bool
    x: float | None = Field(default=None, ge=0, le=100)
    y: float | None = Field(default=None, ge=0, le=100)


class VisionResult(Model):
    items: list[Detection] = Field(max_length=24)


class ReminderSettings(Model):
    enabled: bool
    at_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class WeightLog(Model):
    weight_kg: float = Field(ge=25, le=300)
    target_weight_kg: float | None = Field(default=None, ge=25, le=300)


class BarcodeFoodCreate(Food):
    code: str = Field(min_length=8, max_length=18)
