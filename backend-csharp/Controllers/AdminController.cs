using backend_csharp.Contracts;
using backend_csharp.Data;
using backend_csharp.Extensions;
using backend_csharp.Models;
using backend_csharp.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace backend_csharp.Controllers;

[ApiController]
[Authorize(Roles = UserRoles.Admin)]
[Route("api/[controller]")]
public sealed class AdminController(AppDbContext db) : ControllerBase
{
    [HttpGet("users")]
    public async Task<ActionResult<IReadOnlyList<UserResponse>>> Users()
    {
        return Ok(await db.Users
            .OrderByDescending(user => user.CreatedAt)
            .Select(user => new UserResponse(
                user.Id,
                user.DisplayName,
                user.Email,
                user.Role,
                user.CreatedAt))
            .ToListAsync());
    }

    [HttpPatch("users/{userId:guid}/role")]
    public async Task<ActionResult<UserResponse>> ChangeRole(
        Guid userId,
        ChangeRoleRequest request)
    {
        if (!UserRoles.IsValid(request.Role))
        {
            return BadRequest(new { error = "Role must be Admin or User." });
        }

        var user = await db.Users.FindAsync(userId);
        if (user is null)
        {
            return NotFound();
        }

        if (user.Id == User.GetUserId() && request.Role != UserRoles.Admin)
        {
            return BadRequest(new { error = "You cannot demote your own account." });
        }

        user.Role = request.Role;
        await db.SaveChangesAsync();
        return Ok(JwtTokenService.ToUserResponse(user));
    }

    [HttpDelete("users/{userId:guid}")]
    public async Task<IActionResult> DeleteUser(Guid userId)
    {
        if (userId == User.GetUserId())
        {
            return BadRequest(new { error = "You cannot delete your own account." });
        }

        var user = await db.Users.FindAsync(userId);
        if (user is null)
        {
            return NoContent();
        }

        db.Users.Remove(user);
        await db.SaveChangesAsync();
        return NoContent();
    }

    [HttpGet("stats")]
    public async Task<IActionResult> Stats()
    {
        var since = DateTime.UtcNow.Date.AddDays(-6);
        var newUsersByDay = await db.Users
            .Where(user => user.CreatedAt >= since)
            .GroupBy(user => user.CreatedAt.Date)
            .Select(group => new
            {
                date = group.Key,
                count = group.Count()
            })
            .OrderBy(item => item.date)
            .ToListAsync();

        return Ok(new
        {
            totalUsers = await db.Users.CountAsync(),
            adminUsers = await db.Users.CountAsync(user =>
                user.Role == UserRoles.Admin),
            totalFavorites = await db.Favorites.CountAsync(),
            totalSearches = await db.SearchHistory.CountAsync(),
            totalRecentPlays = await db.RecentPlays.CountAsync(),
            newUsersByDay
        });
    }
}
