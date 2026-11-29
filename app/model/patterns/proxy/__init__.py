from app.model.patterns.proxy.access_checker import ProjectAccessChecker
from app.model.patterns.proxy.analytics_access_proxy import AssignmentAccessProxy, StatisticsAccessProxy
from app.model.patterns.proxy.permissions import ProjectPermission, has_permission
from app.model.patterns.proxy.project_access_proxy import ProjectAccessProxy
from app.model.patterns.proxy.task_access_proxy import TaskAccessProxy

__all__ = [
    "AssignmentAccessProxy",
    "StatisticsAccessProxy",
    "ProjectAccessChecker",
    "ProjectAccessProxy",
    "ProjectPermission",
    "TaskAccessProxy",
    "has_permission",
]
