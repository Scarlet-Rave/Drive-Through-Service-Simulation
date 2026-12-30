"""The settings of one restaurant and the limits a visitor can choose from."""
from pydantic import BaseModel, ConfigDict, Field, model_validator

OPENS, LUNCH_START, LUNCH_END, CLOSES = 0, 60, 120, 180  # Minutes after 11:00
MOST_STAFF = 6


class Setup(BaseModel):
    """The original project did not record its times, so the default times and car numbers are assumptions."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    staff: int = Field(1, ge=1, le=MOST_STAFF, description="Kitchen staff from 11:00 to 14:00")
    lunch_staff: int = Field(1, ge=1, le=MOST_STAFF, description="Kitchen staff from 12:00 to 13:00")
    quiet_cars: float = Field(18, ge=2, le=60, description="Cars an hour before and after lunch")
    lunch_cars: float = Field(34, ge=2, le=60, description="Cars an hour from 12:00 to 13:00")
    order: float = Field(0.9, ge=0.2, le=5, description="Average minutes to order")
    payment: float = Field(0.6, ge=0.2, le=5, description="Average minutes to pay")
    cooking: float = Field(4, ge=0.5, le=15, description="Average minutes to cook one order")
    handover: float = Field(0.4, ge=0.2, le=5, description="Average minutes to hand over the food")

    @model_validator(mode="after")
    def lunch_has_enough_staff(self):
        if self.lunch_staff < self.staff:
            raise ValueError("Lunch needs at least as many kitchen staff as the quiet hours.")
        return self
