#pip install pytube

from pytube import YouTube

# Download YouTube video
yt = YouTube("https://www.youtube.com/watch?v=9zSPqfiXS78")

# Choose the stream with desired resolution
stream = yt.streams.filter(res="720p").first()  # Download 720p stream
stream.download(output_path=".", filename="example.mp4")