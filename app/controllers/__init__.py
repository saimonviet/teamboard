"""CONTROLLER (MVC) — các endpoint FastAPI.

Mỗi `*_controller.py` nhận request, kiểm tra đầu vào bằng View (schema Pydantic), gọi tầng Model
(Service -> Repository, qua Proxy kiểm tra quyền) và trả về View. Controller không chứa nghiệp vụ
và không truy vấn DB. `dependencies.py` lắp ráp Service/Proxy cho từng request (Dependency Injection),
`router.py` gom router của mọi controller, `error_handlers.py` chuyển exception nghiệp vụ thành JSON.
"""
