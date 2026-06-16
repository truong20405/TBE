using System.ComponentModel.DataAnnotations;

namespace backend_csharp.Models;

public sealed class SearchHistory
{
    public long Id { get; set; }
    public Guid UserId { get; set; }
    public AppUser User { get; set; } = null!;

    [MaxLength(300)]
    public string Query { get; set; } = string.Empty;

    public DateTime SearchedAt { get; set; } = DateTime.UtcNow;
}
