using System.ComponentModel.DataAnnotations;

namespace backend_csharp.Contracts;

public sealed record RegisterRequest(
    [Required, MaxLength(120)] string DisplayName,
    [Required, EmailAddress, MaxLength(320)] string Email,
    [Required, MinLength(8), MaxLength(128)] string Password);

public sealed record LoginRequest(
    [Required, EmailAddress, MaxLength(320)] string Email,
    [Required, MaxLength(128)] string Password);

public sealed record GoogleLoginRequest(
    [Required] string Token);

public sealed record UserResponse(
    Guid Id,
    string DisplayName,
    string Email,
    string Role,
    DateTime CreatedAt);

public sealed record AuthResponse(
    string Token,
    DateTime ExpiresAt,
    UserResponse User);
