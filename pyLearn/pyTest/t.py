
# Importing Image class from PIL module
from PIL import Image
 
# Opens a image in RGB mode
im = Image.open(r"C:\Users\rampal\Desktop\photo\DSC02265.jpg")
 
# Size of the image in pixels (size of original image)
# (This is not mandatory)
width, height = im.size
 
# Setting the points for cropped image
left = 6
top = height / 4
right = 174
bottom = 3 * height / 4
 
# Cropped image of above dimension
# (It will not change original image)
#im1 = im.crop((left, top, right, bottom))
newsize = (1024, 800)
im1 = im.resize(newsize)
# Shows the image in image viewer
im1.show()
im1.save('i1.jpg')