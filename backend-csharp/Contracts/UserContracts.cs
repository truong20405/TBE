using System.ComponentModel.DataAnnotations;

namespace backend_csharp.Contracts;

public sealed record TrackRequest(
    [Required, RegularExpression(@"^[A-Za-z0-9_-]{11}$")] string VideoId,
    [Required, MaxLength(500)] string Title,
    [MaxLength(300)] string Channel,
    [MaxLength(2000)] string Thumbnail,
    [MaxLength(20)] string Duration);

public sealed record TrackResponse(
    long Id,
    string VideoId,
    string Title,
    string Channel,
    string Thumbnail,
    string Duration,
    DateTime Timestamp);

public sealed record SearchRequest(
    [Required, MinLength(1), MaxLength(300)] string Query);

public sealed record SearchResponse(
    long Id,
    string Query,
    DateTime SearchedAt);

public sealed record ChangeRoleRequest(
    [Required] string Role);
