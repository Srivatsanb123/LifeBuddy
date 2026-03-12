from fastapi import APIRouter
from app.api.routes import embedding_routes, retrieval_routes, agent_routes

router = APIRouter()

router.include_router(embedding_routes.router)
router.include_router(retrieval_routes.router)
router.include_router(agent_routes.router)
