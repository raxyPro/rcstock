from moviepy.editor import VideoFileClip

# Load the video file
clip = VideoFileClip(r"C:\Users\Hp\Dropbox\Gwalior Trip 2023\Video\VID20231231225007.mp4")

# Resize the video (optional)
clip_resized = clip.resize(height=720)  # Resize to 720p (you can change height)

# Write the compressed video with lower bitrate
clip_resized.write_videofile(r"C:\Users\Hp\Dropbox\Gwalior Trip 2023\Video\VID20231231225007_small.mp4", bitrate="800k")  # Adjust bitrate as needed
