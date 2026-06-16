using System.ComponentModel.DataAnnotations;

namespace backend_csharp.Models;

public sealed class AppUser
{
    public Guid Id { get; set; } = Guid.NewGuid();

    [MaxLength(120)]
    public string DisplayName { get; set; } = string.Empty;

    [MaxLength(320)]
    public string Email { get; set; } = string.Empty;

    [MaxLength(320)]
    public string NormalizedEmail { get; set; } = string.Empty;

    public string? PasswordHash { get; set; }

    [MaxLength(100)]
    public string? GoogleSubject { get; set; }

    [MaxLength(16)]
    public string Role { get; set; } = UserRoles.User;

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public ICollection<Favorite> Favorites { get; set; } = [];
    public ICollection<SearchHistory> SearchHistory { get; set; } = [];
    public ICollection<RecentPlay> RecentPlays { get; set; } = [];
}

public static class UserRoles
{
    public const string Admin = "Admin";
    public const string User = "User";

    public static bool IsValid(string role) =>
        role is Admin or User;
}
