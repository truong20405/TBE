using backend_csharp.Contracts;
using backend_csharp.Data;
using backend_csharp.Extensions;
using backend_csharp.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace backend_csharp.Controllers;

[ApiController]
[Authorize]
[Route("api/[controller]")]
public sealed class UserController(AppDbContext db) : ControllerBase
{
    [HttpGet("favorites")]
    public async Task<ActionResult<IReadOnlyList<TrackResponse>>> Favorites()
    {
        var userId = User.GetUserId();
        return Ok(await db.Favorites
            .Where(item => item.UserId == userId)
            .OrderByDescending(item => item.CreatedAt)
            .Select(item => new TrackResponse(
                item.Id,
                item.VideoId,
                item.Title,
                item.Channel,
                item.Thumbnail,
                item.Duration,
                item.CreatedAt))
            .ToListAsync());
    }

    [HttpPost("favorites")]
    public async Task<ActionResult<TrackResponse>> AddFavorite(
        TrackRequest request)
    {
        var userId = User.GetUserId();
        var existing = await db.Favorites.SingleOrDefaultAsync(item =>
            item.UserId == userId && item.VideoId == request.VideoId);
        if (existing is not null)
        {
            return Ok(ToResponse(existing));
        }

        var favorite = new Favorite
        {
            UserId = userId,
            VideoId = request.VideoId,
            Title = request.Title.Trim(),
            Channel = request.Channel.Trim(),
            Thumbnail = request.Thumbnail.Trim(),
            Duration = request.Duration.Trim()
        };
        db.Favorites.Add(favorite);
        await db.SaveChangesAsync();
        return CreatedAtAction(nameof(Favorites), ToResponse(favorite));
    }

    [HttpDelete("favorites/{videoId}")]
    public async Task<IActionResult> RemoveFavorite(string videoId)
    {
        var userId = User.GetUserId();
        var favorite = await db.Favorites.SingleOrDefaultAsync(item =>
            item.UserId == userId && item.VideoId == videoId);
        if (favorite is null)
        {
            return NoContent();
        }

        db.Favorites.Remove(favorite);
        await db.SaveChangesAsync();
        return NoContent();
    }

    [HttpGet("search-history")]
    public async Task<ActionResult<IReadOnlyList<SearchResponse>>> SearchHistory()
    {
        var userId = User.GetUserId();
        return Ok(await db.SearchHistory
            .Where(item => item.UserId == userId)
            .OrderByDescending(item => item.SearchedAt)
            .Take(50)
            .Select(item => new SearchResponse(
                item.Id,
                item.Query,
                item.SearchedAt))
            .ToListAsync());
    }

    [HttpPost("search-history")]
    public async Task<ActionResult<SearchResponse>> AddSearch(
        SearchRequest request)
    {
        var search = new SearchHistory
        {
            UserId = User.GetUserId(),
            Query = request.Query.Trim()
        };
        db.SearchHistory.Add(search);
        await db.SaveChangesAsync();
        return Ok(new SearchResponse(search.Id, search.Query, search.SearchedAt));
    }

    [HttpDelete("search-history")]
    public async Task<IActionResult> ClearSearchHistory()
    {
        var userId = User.GetUserId();
        await db.SearchHistory
            .Where(item => item.UserId == userId)
            .ExecuteDeleteAsync();
        return NoContent();
    }

    [HttpGet("recent")]
    public async Task<ActionResult<IReadOnlyList<TrackResponse>>> Recent()
    {
        var userId = User.GetUserId();
        return Ok(await db.RecentPlays
            .Where(item => item.UserId == userId)
            .OrderByDescending(item => item.PlayedAt)
            .Take(5)
            .Select(item => new TrackResponse(
                item.Id,
                item.VideoId,
                item.Title,
                item.Channel,
                item.Thumbnail,
                item.Duration,
                item.PlayedAt))
            .ToListAsync());
    }

    [HttpPost("recent")]
    public async Task<ActionResult<TrackResponse>> AddRecent(
        TrackRequest request)
    {
        var userId = User.GetUserId();
        await using var transaction = await db.Database.BeginTransactionAsync();
        var recent = await db.RecentPlays.SingleOrDefaultAsync(item =>
            item.UserId == userId && item.VideoId == request.VideoId);
        if (recent is null)
        {
            recent = new RecentPlay
            {
                UserId = userId,
                VideoId = request.VideoId
            };
            db.RecentPlays.Add(recent);
        }

        recent.Title = request.Title.Trim();
        recent.Channel = request.Channel.Trim();
        recent.Thumbnail = request.Thumbnail.Trim();
        recent.Duration = request.Duration.Trim();
        recent.PlayedAt = DateTime.UtcNow;
        await db.SaveChangesAsync();

        var overflow = await db.RecentPlays
            .Where(item => item.UserId == userId)
            .OrderByDescending(item => item.PlayedAt)
            .Skip(5)
            .ToListAsync();
        db.RecentPlays.RemoveRange(overflow);
        await db.SaveChangesAsync();
        await transaction.CommitAsync();

        return Ok(ToResponse(recent));
    }

    private static TrackResponse ToResponse(Favorite item) =>
        new(
            item.Id,
            item.VideoId,
            item.Title,
            item.Channel,
            item.Thumbnail,
            item.Duration,
            item.CreatedAt);

    private static TrackResponse ToResponse(RecentPlay item) =>
        new(
            item.Id,
            item.VideoId,
            item.Title,
            item.Channel,
            item.Thumbnail,
            item.Duration,
            item.PlayedAt);
}
