"""MODEL (MVC) — dữ liệu và nghiệp vụ của hệ thống.

- entities/      entity SQLAlchemy ánh xạ các bảng (+ enums)
- services/      nghiệp vụ; Controller gọi vào đây (qua Proxy)
- repositories/  truy cập DB + UnitOfWork — Service không truy vấn DB trực tiếp
- patterns/      9 Design Pattern (Repository/Facade/Proxy/Factory/Composite/State/Command/Observer/Strategy)
- events/        domain event + handler (thông báo, nhật ký hoạt động)
"""
