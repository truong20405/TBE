using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using backend_csharp.Contracts;
using backend_csharp.Models;
using Microsoft.IdentityModel.Tokens;

namespace backend_csharp.Services;

public sealed class JwtTokenService(IConfiguration configuration)
{
    public AuthResponse Create(AppUser user)
    {
        var expiresAt = DateTime.UtcNow.AddMinutes(
            configuration.GetValue("Jwt:ExpiresMinutes", 1440));
        var claims = new[]
        {
            new Claim(JwtRegisteredClaimNames.Sub, user.Id.ToString()),
            new Claim(JwtRegisteredClaimNames.Email, user.Email),
            new Claim(ClaimTypes.Name, user.DisplayName),
            new Claim(ClaimTypes.Role, user.Role)
        };
        var credentials = new SigningCredentials(
            new SymmetricSecurityKey(
                Encoding.UTF8.GetBytes(configuration["Jwt:Key"]!)),
            SecurityAlgorithms.HmacSha256);
        var token = new JwtSecurityToken(
            issuer: configuration["Jwt:Issuer"],
            audience: configuration["Jwt:Audience"],
            claims: claims,
            expires: expiresAt,
            signingCredentials: credentials);

        return new AuthResponse(
            new JwtSecurityTokenHandler().WriteToken(token),
            expiresAt,
            ToUserResponse(user));
    }

    public static UserResponse ToUserResponse(AppUser user) =>
        new(
            user.Id,
            user.DisplayName,
            user.Email,
            user.Role,
            user.CreatedAt);
}
