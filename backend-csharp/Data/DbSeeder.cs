using backend_csharp.Models;
using Microsoft.EntityFrameworkCore;

namespace backend_csharp.Data;

public static class DbSeeder
{
    public static async Task InitializeAsync(
        IServiceProvider services,
        IConfiguration configuration)
    {
        await using var scope = services.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        await db.Database.MigrateAsync();

        var email = configuration["AdminSeed:Email"]?.Trim();
        var password = configuration["AdminSeed:Password"];
        var displayName = configuration["AdminSeed:DisplayName"]?.Trim()
            ?? "System Admin";
        if (string.IsNullOrWhiteSpace(email) || string.IsNullOrWhiteSpace(password))
        {
            return;
        }

        var normalizedEmail = email.ToUpperInvariant();
        if (await db.Users.AnyAsync(user =>
                user.NormalizedEmail == normalizedEmail))
        {
            return;
        }

        db.Users.Add(new AppUser
        {
            DisplayName = displayName,
            Email = email.ToLowerInvariant(),
            NormalizedEmail = normalizedEmail,
            PasswordHash = BCrypt.Net.BCrypt.HashPassword(password),
            Role = UserRoles.Admin
        });
        await db.SaveChangesAsync();
    }
}
