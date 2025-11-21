import discord
from discord.ext import commands
import yt_dlp
import asyncio
from collections import deque
import googleapiclient.discovery

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='$', intents=intents)

# YouTube API setup
YOUTUBE_API_KEY = 'AIzaSyAOmsnjQai9NUy4UTE9Sc4lPLmb4Un56Gs'  # Replace with your API key
youtube = googleapiclient.discovery.build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)

# Queue for songs
song_queue = deque()
current_song = None

# yt-dlp options for audio extraction
ytdl_format_options = {
    'format': 'bestaudio/best',
    'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
}

ffmpeg_options = {
    'options': '-vn',
}

ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=False):
        loop = loop or asyncio.get_event_loop()
        data = await loop.run_in_executor(None, lambda: ytdl.extract_info(url, download=not stream))
        if 'entries' in data:
            data = data['entries'][0]
        filename = data['url'] if stream else ytdl.prepare_filename(data)
        return cls(discord.FFmpegPCMAudio(filename, **ffmpeg_options), data=data)

def search_youtube(query):
    request = youtube.search().list(
        part='snippet',
        q=query,
        type='video',
        maxResults=1
    )
    response = request.execute()
    if response['items']:
        video_id = response['items'][0]['id']['videoId']
        return f'https://www.youtube.com/watch?v={video_id}'
    return None

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user}')

@bot.command()
async def join(ctx):
    if ctx.author.voice:
        channel = ctx.author.voice.channel
        await channel.connect()
    else:
        await ctx.send("You need to be in a voice channel!")

@bot.command()
async def leave(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
    else:
        await ctx.send("Not connected to a voice channel.")

@bot.command()
async def play(ctx, *, query):
    if not ctx.voice_client:
        await ctx.invoke(join)
    
    async with ctx.typing():
        try:
            # If it's a URL, use directly; otherwise, search YouTube
            if 'youtube.com' in query or 'youtu.be' in query:
                url = query
            else:
                url = search_youtube(query)
                if not url:
                    await ctx.send("No results found.")
                    return
            
            player = await YTDLSource.from_url(url, loop=bot.loop, stream=True)
            song_queue.append(player)
            if not ctx.voice_client.is_playing():
                await play_next(ctx)
            else:
                await ctx.send(f'Added to queue: {player.title}')
        except Exception as e:
            await ctx.send(f'Error: {str(e)}')

async def play_next(ctx):
    if song_queue:
        player = song_queue.popleft()
        current_song = player
        ctx.voice_client.play(player, after=lambda e: asyncio.run_coroutine_threadsafe(play_next(ctx), bot.loop))
        await ctx.send(f'Now playing: {player.title}')
    else:
        current_song = None

@bot.command()
async def skip(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send("Skipped!")
    else:
        await ctx.send("Nothing playing.")

@bot.command()
async def queue(ctx):
    if song_queue:
        queue_list = [f"{i+1}. {song.title}" for i, song in enumerate(song_queue)]
        await ctx.send("\n".join(queue_list))
    else:
        await ctx.send("Queue is empty.")

@bot.command()
async def stop(ctx):
    song_queue.clear()
    if ctx.voice_client:
        ctx.voice_client.stop()
    await ctx.send("Stopped and cleared queue.")

# Run the bot
bot.run('MTQ0MTU0NTY0MTQ3NzE0ODc5Ng.G4Ajbf.lk4sUg1uU5_9RFoHMbqkRsK2pILNdPR5pDuXHo')
