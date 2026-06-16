# TBE Neon Music - Kiến trúc 3 server

Hệ thống đã được tách thành ba ứng dụng deploy độc lập:

| Thành phần | Công nghệ | Cổng mặc định |
| --- | --- | --- |
| `youtube-service/` | Flask, yt-dlp, Flask-Cors | `5002` |
| `backend-csharp/` | ASP.NET Core 8, EF Core, PostgreSQL, JWT | `5000` |
| `frontend-python/` | Flet 0.85 Web/Desktop, flet-audio | `8550` |

Thư mục gốc chỉ giữ cấu hình chung. Mã chạy chính nằm trong ba folder ở trên.

## Chạy nhanh bằng Docker

```bash
docker compose up --build
```

Docker Compose reads the Neon database URL from the local `.env` file.

Mở `http://localhost:8550`.

Tài khoản admin local được seed:

```text
Email: admin@example.com
Password: ChangeMe123!
```

Đổi toàn bộ secret và mật khẩu mặc định trước khi deploy.

## Chạy từng dịch vụ

### Server 1 - YouTube service

```bash
cd youtube-service
python -m pip install -r requirements.txt
python app.py
```

Production:

```bash
gunicorn --bind 0.0.0.0:5002 --workers 2 --threads 4 app:app
```

Biến môi trường:

```text
PORT=5002
CORS_ORIGINS=https://frontend.example.com
```

API:

- `GET /health`
- `GET /api/search?q=lofi&limit=20`
- `GET /api/mix/{videoId}`
- `GET /api/info/{videoId}`
- `GET /api/stream/{videoId}`

URL stream của YouTube có thời hạn. Frontend gọi lại `/api/stream` mỗi lần phát.

### Server 2 - Backend C#

Backend cần PostgreSQL đang chạy hoặc connection string từ Neon/Supabase:

```powershell
cd backend-csharp
$env:ConnectionStrings__DefaultConnection="Host=HOST;Port=5432;Database=DB;Username=USER;Password=PASSWORD;SSL Mode=Require;Trust Server Certificate=true"
$env:Jwt__Key="RANDOM_SECRET_AT_LEAST_32_BYTES"
$env:AdminSeed__Password="A_STRONG_ADMIN_PASSWORD"
dotnet run
```

Neon quick setup:

```powershell
cd backend-csharp
$env:DATABASE_URL="postgresql://neondb_owner:YOUR_PASSWORD@YOUR_NEON_HOST/neondb?sslmode=require&channel_binding=require"
$env:Jwt__Key="RANDOM_SECRET_AT_LEAST_32_BYTES"
$env:AdminSeed__Password="A_STRONG_ADMIN_PASSWORD"
dotnet run
```

In the Neon console, click `Show password` before copying the snippet. The
masked password shown in screenshots cannot be used. `DATABASE_URL` and
`NEON_DATABASE_URL` override the local `ConnectionStrings:DefaultConnection`
value.

Migration `InitialCreate` tự chạy khi ứng dụng khởi động. Swagger ở
`http://localhost:5000/swagger`.

Nhóm API:

- `/api/auth`: đăng ký, đăng nhập, Google OAuth, hồ sơ hiện tại.
- `/api/user`: yêu thích, lịch sử tìm kiếm, năm bài nghe gần nhất.
- `/api/admin`: người dùng, role, xóa tài khoản, thống kê.

Backend chặn user thường khỏi toàn bộ `/api/admin` bằng JWT role. Admin không thể tự hạ role hoặc tự xóa tài khoản.

### Server 3 - Flet frontend

```bash
cd frontend-python
python -m pip install -r requirements.txt
flet run --web --host "*" --port 8550 main.py
```

Desktop:

```bash
python main.py
```

`config.json` cung cấp giá trị local. Biến môi trường cùng tên luôn được ưu tiên:

```text
BACKEND_URL=https://api.example.com
YOUTUBE_SERVICE_URL=https://youtube.example.com
```

Flet 0.85 dùng `page.shared_preferences`, là API thay thế hiện tại cho
`page.client_storage`, để lưu JWT theo client.

## Google OAuth

1. Tạo OAuth 2.0 Web Client trong Google Cloud Console.
2. Với local Docker, thêm Authorized JavaScript origin
   `http://localhost:8550` và redirect URI
   `http://localhost:8550/oauth_callback`.
3. Thêm vào file `.env`:

```text
GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET=YOUR_GOOGLE_CLIENT_SECRET
GOOGLE_REDIRECT_URL=http://localhost:8550/oauth_callback
```

4. Chạy lại `docker compose up --build -d`.
5. Server 2 tự nhận `Google__ClientId` từ cùng `GOOGLE_CLIENT_ID` qua
   `docker-compose.yml`.

Backend chấp nhận Google ID token hoặc access token và xác minh audience trước khi tạo JWT nội bộ.

## CORS khi deploy ba domain

Server 1:

```text
CORS_ORIGINS=https://music.example.com
```

Server 2:

```text
Cors__AllowedOrigins__0=https://music.example.com
```

Có thể thêm origin bằng `Cors__AllowedOrigins__1`, `__2`, v.v. Không dùng `*`
ở production nếu không cần thiết.

## Kiểm thử

```bash
cd youtube-service
python -m pytest -q

cd ../frontend-python
python -m pytest -q

cd ../backend-csharp
dotnet build
```

Checklist tích hợp:

1. Đăng nhập User phải vào player và nhận `403` nếu gọi `/api/admin`.
2. Đăng nhập Admin phải vào dashboard và có thể chuyển sang player.
3. Tìm và phát một bài, sau đó kiểm tra audio phát từ URL Server 1 trả về.
4. Phát sáu video khác nhau; `GET /api/user/recent` và bảng `RecentPlays` chỉ còn năm bản ghi.
5. Gọi API từ domain Server 3 và kiểm tra không có lỗi CORS.
