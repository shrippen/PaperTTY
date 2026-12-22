"""The packing code as it stood before one shared function replaced it (commit b3419b0).

Copied word for word; only renamed and turned into functions that take the driver as `self`.
"""


# drivers_full.py, WaveshareFull.get_frame_buffer
def full_buffer(self, image, reverse=False):
    buf = [0xFF if reverse else 0x00] * int(self.width * self.height / 8)
    # Set buffer to value of Python Imaging Library image.
    # Image must be in mode 1.
    image_monocolor = image.convert('1')
    imwidth, imheight = image_monocolor.size
    if imwidth != self.width or imheight != self.height:
        raise ValueError('Image must be same dimensions as display: required ({0}x{1}), got ({2}x{3})'
                         .format(self.width, self.height, imwidth, imheight))

    pixels = image_monocolor.load()
    for y in range(self.height):
        for x in range(self.width):
            # Set the bits for the column of pixels at the current position.
            if reverse:
                if pixels[x, y] == 0:
                    buf[int((x + y * self.width) / 8)] &= ~(0x80 >> (x % 8))
            else:
                if pixels[x, y] != 0:
                    buf[int((x + y * self.width) / 8)] |= (0x80 >> (x % 8))
    return buf


# drivers_full.py, EPD3in7.pack_image
def epd3in7_image(self, image):
    """Packs a PIL image for transfer over SPI to the driver board."""

    #Load image into a frame buffer
    frame_buffer = list(image.getdata())

    #Step is the number of input bytes (bytes from the image) we
    #can pack into a single byte of the output bytes (packed buffer).
    #This is currently hard-coded to 8, because only 1bpp mode is supported.
    step = 8

    #Set the size of packed_buffer to be the length of the
    #frame buffer (total input bytes) divided by a step
    #(input bytes needed per packed byte).
    packed_buffer = [0x00] * (len(frame_buffer) // step)

    #Step through the frame buffer and pack its bytes
    #into packed_buffer.
    for i in range(0, len(frame_buffer), step):
        pack_1bpp(self, packed_buffer, i // step, frame_buffer[i:i+step])

    return packed_buffer


# drivers_full.py, EPD3in7.pack_1bpp
def pack_1bpp(self, packed_buffer, i, eightBytes):
    """Pack an image in 1bpp format.

    This only works for black and white images.
    This code would look nicer with a loop, but using bitwise operators
    like this is significantly faster. So the ugly code stays ;)
    """
    packed_buffer[i] = \
        (128 if eightBytes[0] else 0) | \
        (64 if eightBytes[1] else 0) | \
        (32 if eightBytes[2] else 0) | \
        (16 if eightBytes[3] else 0) | \
        (8 if eightBytes[4] else 0) | \
        (4 if eightBytes[5] else 0) | \
        (2 if eightBytes[6] else 0) | \
        (1 if eightBytes[7] else 0)


# drivers_partial.py, WavesharePartial.get_frame_buffer
def partial_buffer(self, image):
    buf = [0x00] * int(self.width * self.height / 8)
    # Set buffer to value of Python Imaging Library image.
    # Image must be in mode 1.
    image_monocolor = image.convert('1')
    imwidth, imheight = image_monocolor.size
    if imwidth != self.width or imheight != self.height:
        raise ValueError('Image must be same dimensions as display \
            ({0}x{1}).'.format(self.width, self.height))

    pixels = image_monocolor.load()
    for y in range(self.height):
        for x in range(self.width):
            # Set the bits for the column of pixels at the current position.
            if pixels[x, y] != 0:
                buf[int((x + y * self.width) / 8)] |= 0x80 >> (x % 8)
    return buf


# drivers_partial.py, WavesharePartial.set_frame_memory
def partial_memory(self, image, x, y):
    if image is None or x < 0 or y < 0:
        return
    image_monocolor = image.convert('1')
    image_width, image_height = image_monocolor.size
    # x point must be the multiple of 8 or the last 3 bits will be ignored
    x = x & 0xF8
    image_width = image_width & 0xF8
    if x + image_width >= self.width:
        x_end = self.width - 1
    else:
        x_end = x + image_width - 1
    if y + image_height >= self.height:
        y_end = self.height - 1
    else:
        y_end = y + image_height - 1
    self.set_memory_area(x, y, x_end, y_end)
    self.set_memory_pointer(x, y)
    self.send_command(self.WRITE_RAM)
    # send the image data
    pixels = image_monocolor.load()
    byte_to_send = 0x00
    for j in range(0, y_end - y + 1):
        # 1 byte = 8 pixels, steps of i = 8
        for i in range(0, x_end - x + 1):
            # Set the bits for the column of pixels at the current position.
            if pixels[i, j] != 0:
                byte_to_send |= 0x80 >> (i % 8)
            if i % 8 == 7:
                self.send_data(byte_to_send)
                byte_to_send = 0x00


# drivers_partial.py, EPD2in13.set_frame_memory
def epd2in13_memory(self, image, x, y):
    if image is None or x < 0 or y < 0:
        return
    image_monocolor = image.convert('1')
    image_width, image_height = image_monocolor.size
    # x point must be the multiple of 8 or the last 3 bits will be ignored
    x = x & 0xF8
    image_width = image_width & 0xF8
    if x + image_width >= self.width:
        x_end = self.width - 1
    else:
        x_end = x + image_width - 1
    if y + image_height >= self.height:
        y_end = self.height - 1
    else:
        y_end = y + image_height - 1
    self.set_memory_area(x, y, x_end, y_end)
    # send the image data
    pixels = image_monocolor.load()
    byte_to_send = 0x00
    for j in range(y, y_end + 1):
        self.set_memory_pointer(x, j)
        self.send_command(self.WRITE_RAM)
        # 1 byte = 8 pixels, steps of i = 8
        for i in range(x, x_end + 1):
            # Set the bits for the column of pixels at the current position.
            if pixels[i - x, j - y] != 0:
                byte_to_send |= 0x80 >> (i % 8)
            if i % 8 == 7:
                self.send_data(byte_to_send)
                byte_to_send = 0x00


# drivers_color.py, EPD7in5b_V2.getbuffer
def epd7in5bv2_buffer(self, image):
    img = image
    imwidth, imheight = img.size
    if(imwidth == self.width and imheight == self.height):
        img = img.convert('1')
    elif(imwidth == self.height and imheight == self.width):
        # image has correct dimensions, but needs to be rotated
        img = img.rotate(90, expand=True).convert('1')
    else:
        print("Wrong image dimensions: must be " + str(self.width) + "x" + str(self.height))
            # return a blank buffer
        return [0x00] * (int(self.width/8) * self.height)

    buf = bytearray(img.tobytes('raw'))
        # The bytes need to be inverted, because in the PIL world 0=black and 1=white, but
        # in the e-paper world 0=white and 1=black.
    for i in range(len(buf)):
        buf[i] ^= 0xFF
    return buf


# drivers_4in2.py, EPD4in2.set_frame_buffer
def epd4in2_region(self, x, y, image):
    """Updates self.frame_buffer with image at (x, y)"""

    image_monocolor = image.convert('1')
    imwidth, imheight = image_monocolor.size
    pixels = image_monocolor.load()

    for j in range(imheight):
        idxj = (y + j) * self.width // 8
        for i in range(imwidth):
            idiv, irem = divmod(x + i, 8)
            mask = 0b10000000 >> irem
            idxi = idiv
            if pixels[i, j] != 0:
                self.frame_buffer[idxi + idxj] |= mask
            else:
                self.frame_buffer[idxi + idxj] &= ~mask


# drivers_extended.py, WaveshareBuffered.frame_bytes
def buffered_bytes(self, invert=False):
    """The frame buffer packed for the panel: one bit per pixel, 1 = white.

    Set `invert` for the controllers that expect 1 = black.
    """
    if self.frame_buffer is None:
        self.new_frame_buffer()
    buf = bytearray(self.frame_buffer.tobytes('raw'))
    if invert:
        for i in range(len(buf)):
            buf[i] ^= 0xFF
    return buf
