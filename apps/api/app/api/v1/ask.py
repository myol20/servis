from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import Questions, owned_resource, rate_limited
from app.models import RoleName, User, Vehicle
from app.schemas.ask import AskRequest, AskResponse

router = APIRouter(tags=["ask"])

Asker = Annotated[
    User, Depends(rate_limited("ask", "questions_max_per_user", RoleName.VEHICLE_OWNER))
]
OwnedVehicle = Annotated[
    Vehicle, Depends(owned_resource(Vehicle, "vehicle_id", RoleName.VEHICLE_OWNER))
]


@router.post("/vehicles/{vehicle_id}/ask", response_model=AskResponse)
def ask(
    vehicle: OwnedVehicle, user: Asker, data: AskRequest, questions: Questions, response: Response
) -> AskResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return questions.ask(user, vehicle, data)
