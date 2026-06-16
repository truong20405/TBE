using backend_csharp.Models;
using Microsoft.EntityFrameworkCore;

namespace backend_csharp.Data;

public sealed class AppDbContext(DbContextOptions<AppDbContext> options)
    : DbContext(options)
{
    public DbSet<AppUser> Users => Set<AppUser>();
    public DbSet<Favorite> Favorites => Set<Favorite>();
    public DbSet<SearchHistory> SearchHistory => Set<SearchHistory>();
    public DbSet<RecentPlay> RecentPlays => Set<RecentPlay>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<AppUser>()
            .HasIndex(user => user.NormalizedEmail)
            .IsUnique();
        modelBuilder.Entity<AppUser>()
            .HasIndex(user => user.GoogleSubject)
            .IsUnique();

        modelBuilder.Entity<Favorite>()
            .HasIndex(favorite => new { favorite.UserId, favorite.VideoId })
            .IsUnique();
        modelBuilder.Entity<RecentPlay>()
            .HasIndex(play => new { play.UserId, play.VideoId })
            .IsUnique();

        modelBuilder.Entity<AppUser>()
            .HasMany(user => user.Favorites)
            .WithOne(favorite => favorite.User)
            .HasForeignKey(favorite => favorite.UserId)
            .OnDelete(DeleteBehavior.Cascade);
        modelBuilder.Entity<AppUser>()
            .HasMany(user => user.SearchHistory)
            .WithOne(item => item.User)
            .HasForeignKey(item => item.UserId)
            .OnDelete(DeleteBehavior.Cascade);
        modelBuilder.Entity<AppUser>()
            .HasMany(user => user.RecentPlays)
            .WithOne(play => play.User)
            .HasForeignKey(play => play.UserId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}
