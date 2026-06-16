using System.Text;
using backend_csharp.Data;
using backend_csharp.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using Npgsql;

var builder = WebApplication.CreateBuilder(args);

var connectionString = ResolveDatabaseConnectionString(builder.Configuration);
var jwtKey = builder.Configuration["Jwt:Key"]
    ?? throw new InvalidOperationException("Jwt:Key is not configured.");
if (Encoding.UTF8.GetByteCount(jwtKey) < 32)
{
    throw new InvalidOperationException("Jwt:Key must contain at least 32 bytes.");
}

builder.Services.AddDbContext<AppDbContext>(options =>
    options.UseNpgsql(connectionString));
builder.Services.AddScoped<JwtTokenService>();
builder.Services.AddHttpClient();
builder.Services.AddControllers();
builder.Services.AddProblemDetails();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(options =>
{
    options.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "TBE Neon Music API",
        Version = "v1"
    });
    options.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Name = "Authorization",
        Type = SecuritySchemeType.Http,
        Scheme = "bearer",
        BearerFormat = "JWT",
        In = ParameterLocation.Header
    });
    options.AddSecurityRequirement(new OpenApiSecurityRequirement
    {
        {
            new OpenApiSecurityScheme
            {
                Reference = new OpenApiReference
                {
                    Type = ReferenceType.SecurityScheme,
                    Id = "Bearer"
                }
            },
            Array.Empty<string>()
        }
    });
});

var allowedOrigins = builder.Configuration
    .GetSection("Cors:AllowedOrigins")
    .Get<string[]>() ?? ["http://localhost:8550"];
builder.Services.AddCors(options =>
{
    options.AddPolicy("Frontend", policy =>
    {
        if (allowedOrigins.Contains("*"))
        {
            policy.AllowAnyOrigin();
        }
        else
        {
            policy.WithOrigins(allowedOrigins);
        }

        policy.AllowAnyHeader().AllowAnyMethod();
    });
});

builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["Jwt:Issuer"],
            ValidAudience = builder.Configuration["Jwt:Audience"],
            IssuerSigningKey = new SymmetricSecurityKey(
                Encoding.UTF8.GetBytes(jwtKey)),
            ClockSkew = TimeSpan.FromSeconds(30)
        };
    });
builder.Services.AddAuthorization();

var app = builder.Build();

app.UseExceptionHandler();
app.UseSwagger();
app.UseSwaggerUI();
app.UseCors("Frontend");
app.UseAuthentication();
app.UseAuthorization();

app.MapGet("/health", () => Results.Ok(new
{
    status = "ok",
    service = "backend-csharp"
}));
app.MapControllers();

await DbSeeder.InitializeAsync(app.Services, app.Configuration);

app.Run();

static string ResolveDatabaseConnectionString(IConfiguration configuration)
{
    foreach (var key in new[] { "DATABASE_URL", "NEON_DATABASE_URL" })
    {
        var databaseUrl = configuration[key];
        if (!string.IsNullOrWhiteSpace(databaseUrl))
        {
            return NormalizePostgresConnectionString(databaseUrl);
        }
    }

    return configuration.GetConnectionString("DefaultConnection")
        ?? throw new InvalidOperationException(
            "Set DATABASE_URL, NEON_DATABASE_URL, or ConnectionStrings:DefaultConnection.");
}

static string NormalizePostgresConnectionString(string value)
{
    if (!Uri.TryCreate(value, UriKind.Absolute, out var uri)
        || (uri.Scheme != "postgres" && uri.Scheme != "postgresql"))
    {
        return value;
    }

    var builder = new NpgsqlConnectionStringBuilder
    {
        Host = uri.Host,
        Database = Uri.UnescapeDataString(uri.AbsolutePath.TrimStart('/')),
    };

    if (uri.Port > 0)
    {
        builder.Port = uri.Port;
    }

    var userInfo = uri.UserInfo.Split(':', 2);
    if (userInfo.Length > 0)
    {
        builder.Username = Uri.UnescapeDataString(userInfo[0]);
    }

    if (userInfo.Length > 1)
    {
        builder.Password = Uri.UnescapeDataString(userInfo[1]);
    }

    foreach (var parameter in ParseConnectionUriQuery(uri.Query))
    {
        switch (parameter.Key.ToLowerInvariant())
        {
            case "sslmode":
                builder["SSL Mode"] = NormalizeConnectionOptionValue(parameter.Value);
                break;
            case "channel_binding":
                builder["Channel Binding"] = NormalizeConnectionOptionValue(parameter.Value);
                break;
            case "connect_timeout":
                builder["Timeout"] = parameter.Value;
                break;
            case "application_name":
                builder["Application Name"] = parameter.Value;
                break;
            case "pooling":
                builder["Pooling"] = parameter.Value;
                break;
        }
    }

    return builder.ConnectionString;
}

static IEnumerable<KeyValuePair<string, string>> ParseConnectionUriQuery(string query)
{
    if (string.IsNullOrWhiteSpace(query))
    {
        yield break;
    }

    foreach (var part in query.TrimStart('?').Split(
        '&',
        StringSplitOptions.RemoveEmptyEntries))
    {
        var pieces = part.Split('=', 2);
        var key = Uri.UnescapeDataString(pieces[0].Replace("+", " "));
        if (string.IsNullOrWhiteSpace(key))
        {
            continue;
        }

        var value = pieces.Length == 2
            ? Uri.UnescapeDataString(pieces[1].Replace("+", " "))
            : "";
        yield return KeyValuePair.Create(key, value);
    }
}

static string NormalizeConnectionOptionValue(string value)
{
    return value.ToLowerInvariant() switch
    {
        "disable" => "Disable",
        "allow" => "Allow",
        "prefer" => "Prefer",
        "require" => "Require",
        "verify-ca" => "VerifyCA",
        "verify-full" => "VerifyFull",
        _ => value
    };
}

public partial class Program;
