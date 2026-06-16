using backend_csharp.Contracts;
using backend_csharp.Data;
using backend_csharp.Extensions;
using backend_csharp.Models;
using backend_csharp.Services;
using Google.Apis.Auth;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using System.Net.Http.Headers;
using System.Text.Json;

namespace backend_csharp.Controllers;

[ApiController]
[Route("api/[controller]")]
public sealed class AuthController(
    AppDbContext db,
    JwtTokenService tokens,
    IConfiguration configuration,
    IHttpClientFactory httpClientFactory) : ControllerBase
{
    [HttpPost("register")]
    public async Task<ActionResult<AuthResponse>> Register(
        RegisterRequest request)
    {
        var normalizedEmail = request.Email.Trim().ToUpperInvariant();
        if (await db.Users.AnyAsync(user =>
                user.NormalizedEmail == normalizedEmail))
        {
            return Conflict(new { error = "Email is already registered." });
        }

        var user = new AppUser
        {
            DisplayName = request.DisplayName.Trim(),
            Email = request.Email.Trim().ToLowerInvariant(),
            NormalizedEmail = normalizedEmail,
            PasswordHash = BCrypt.Net.BCrypt.HashPassword(request.Password),
            Role = UserRoles.User
        };
        db.Users.Add(user);
        await db.SaveChangesAsync();
        return CreatedAtAction(nameof(Me), tokens.Create(user));
    }

    [HttpPost("login")]
    public async Task<ActionResult<AuthResponse>> Login(LoginRequest request)
    {
        var normalizedEmail = request.Email.Trim().ToUpperInvariant();
        var user = await db.Users.SingleOrDefaultAsync(item =>
            item.NormalizedEmail == normalizedEmail);
        if (user?.PasswordHash is null ||
            !BCrypt.Net.BCrypt.Verify(request.Password, user.PasswordHash))
        {
            return Unauthorized(new { error = "Invalid email or password." });
        }

        return Ok(tokens.Create(user));
    }

    [HttpPost("google")]
    public async Task<ActionResult<AuthResponse>> GoogleLogin(
        GoogleLoginRequest request)
    {
        var clientId = configuration["Google:ClientId"];
        if (string.IsNullOrWhiteSpace(clientId))
        {
            return StatusCode(
                StatusCodes.Status503ServiceUnavailable,
                new { error = "Google login is not configured." });
        }

        GoogleIdentity identity;
        try
        {
            var payload = await GoogleJsonWebSignature.ValidateAsync(
                request.Token,
                new GoogleJsonWebSignature.ValidationSettings
                {
                    Audience = [clientId]
                });
            if (!payload.EmailVerified)
            {
                return Unauthorized(
                    new { error = "Google email is not verified." });
            }
            identity = new GoogleIdentity(
                payload.Subject,
                payload.Email,
                payload.Name);
        }
        catch (InvalidJwtException)
        {
            var accessTokenIdentity = await ValidateAccessTokenAsync(
                request.Token,
                clientId);
            if (accessTokenIdentity is null)
            {
                return Unauthorized(new { error = "Invalid Google token." });
            }

            identity = accessTokenIdentity;
        }

        var normalizedEmail = identity.Email.ToUpperInvariant();
        var user = await db.Users.SingleOrDefaultAsync(item =>
            item.GoogleSubject == identity.Subject ||
            item.NormalizedEmail == normalizedEmail);
        if (user is null)
        {
            user = new AppUser
            {
                DisplayName = identity.Name ?? identity.Email.Split('@')[0],
                Email = identity.Email.ToLowerInvariant(),
                NormalizedEmail = normalizedEmail,
                GoogleSubject = identity.Subject,
                Role = UserRoles.User
            };
            db.Users.Add(user);
        }
        else if (user.GoogleSubject is null)
        {
            user.GoogleSubject = identity.Subject;
        }

        await db.SaveChangesAsync();
        return Ok(tokens.Create(user));
    }

    [Authorize]
    [HttpGet("me")]
    public async Task<ActionResult<UserResponse>> Me()
    {
        var user = await db.Users.FindAsync(User.GetUserId());
        return user is null
            ? NotFound()
            : Ok(JwtTokenService.ToUserResponse(user));
    }

    private async Task<GoogleIdentity?> ValidateAccessTokenAsync(
        string accessToken,
        string clientId)
    {
        var client = httpClientFactory.CreateClient();
        using var tokenInfoResponse = await client.GetAsync(
            "https://oauth2.googleapis.com/tokeninfo?access_token=" +
            Uri.EscapeDataString(accessToken));
        if (!tokenInfoResponse.IsSuccessStatusCode)
        {
            return null;
        }

        using var tokenInfo = JsonDocument.Parse(
            await tokenInfoResponse.Content.ReadAsStreamAsync());
        var root = tokenInfo.RootElement;
        if (!root.TryGetProperty("aud", out var audience) ||
            audience.GetString() != clientId)
        {
            return null;
        }

        client.DefaultRequestHeaders.Authorization =
            new AuthenticationHeaderValue("Bearer", accessToken);
        using var userInfoResponse = await client.GetAsync(
            "https://openidconnect.googleapis.com/v1/userinfo");
        if (!userInfoResponse.IsSuccessStatusCode)
        {
            return null;
        }

        using var userInfo = JsonDocument.Parse(
            await userInfoResponse.Content.ReadAsStreamAsync());
        var user = userInfo.RootElement;
        if (!user.TryGetProperty("sub", out var subject) ||
            !user.TryGetProperty("email", out var email) ||
            !user.TryGetProperty("email_verified", out var emailVerified) ||
            !emailVerified.GetBoolean())
        {
            return null;
        }

        return new GoogleIdentity(
            subject.GetString()!,
            email.GetString()!,
            user.TryGetProperty("name", out var name) ? name.GetString() : null);
    }

    private sealed record GoogleIdentity(
        string Subject,
        string Email,
        string? Name);
}
