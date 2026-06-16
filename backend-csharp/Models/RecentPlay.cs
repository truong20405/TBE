using System.ComponentModel.DataAnnotations;

namespace backend_csharp.Models;

public sealed class RecentPlay
{
    public long Id { get; set; }
    public Guid UserId { get; set; }
    public AppUser User { get; set; } = null!;

    [MaxLength(11)]
    public string VideoId { get; set; } = string.Empty;

    [MaxLength(500)]
    public string Title { get; set; } = string.Empty;

    [MaxLength(300)]
    public string Channel { get; set; } = string.Empty;

    [MaxLength(2000)]
    public string Thumbnail { get; set; } = string.Empty;

    [MaxLength(20)]
    public string Duration { get; set; } = string.Empty;

    public DateTime PlayedAt { get; set; } = DateTime.UtcNow;
}
