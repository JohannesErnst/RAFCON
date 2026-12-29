# Copyright (C) 2017-2018 DLR
#
# All rights reserved. This program and the accompanying materials are made
# available under the terms of the Eclipse Public License v1.0 which
# accompanies this distribution, and is available at
# http://www.eclipse.org/legal/epl-v10.html
#
# Contributors:
# Franz Steinmetz <franz.steinmetz@dlr.de>
# Lukas Becker <lukas.becker@dlr.de>
# Sebastian Brunner <sebastian.brunner@dlr.de>

import os
from gi.repository import Gdk
from gi.repository import Gtk
from gi.repository import GdkPixbuf
import random

import rafcon.gui
from rafcon.gui.design_config import global_design_config, is_custom_design_enabled
from rafcon.gui.utils import wait_for_gui
from rafcon.gui.utils.gtk_utils import append_to_box
from rafcon.utils import log

logger = log.get_logger(__name__)


class SplashScreen(Gtk.Window):

    def __init__(self, width=530, height=350, contains_image=False):
        super(SplashScreen, self).__init__(decorated=False, resizable=False)

        # index for the image rotator
        self.image_index = 0

        # Set the title to rafcon so it is detectable in taskbars
        # set width and height to parameter values, the window manager decides on the position
        self.set_title('RAFCON')
        self.set_default_size(width, height)

        main_vbox = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
        self.set_child(main_vbox)
        self.image = Gtk.Picture()
        # If an img path was defined, create a gtk picture and fill it from a pixelbuffer which is created from the
        # set file path
        if contains_image:
            append_to_box(main_vbox, self.image, expand=True)

        if global_design_config.get_config_value("SPLASH_SCREEN_SHOW_TEXT", True):
            # add label to display text, the text can be changed by the text() method.
            # Align it in the middle of the gtk window
            self.label = Gtk.Label(label="")
            self.label.set_xalign(0.5)
            self.label.set_yalign(0.5)
            append_to_box(main_vbox, self.label, padding=10)
            main_vbox.set_spacing(0)
            label_height = global_design_config.get_config_value("SPLASH_SCREEN_LABEL_HEIGHT", 0)
            self.label.set_size_request(-1, label_height)

        if not os.getenv("RAFCON_START_MINIMIZED", False):
            self.present()

    def set_text(self, text):
        if not global_design_config.get_config_value("SPLASH_SCREEN_SHOW_TEXT", True):
            return
        logger.info(text)
        self.label.set_text(text)
        wait_for_gui()
        return

    def load_image(self, image_path):
        if image_path:
            horizontal_spacing = global_design_config.get_config_value("SPLASH_SCREEN_HORIZONTAL_SPACING", 50)
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(image_path, self.get_default_size()[0] - horizontal_spacing,
                                                            self.get_default_size()[1] - horizontal_spacing)
            self.image.set_paintable(Gdk.Texture.new_for_pixbuf(pixbuf))
            wait_for_gui()
        else:
            logger.debug("Splash screen image path is None")

    def get_images(self):
        images = list()
        splash_screen_path = global_design_config.get_config_value("SPLASH_SCREEN_FOLDER")
        for image_filename in os.listdir(splash_screen_path):
            images.append(os.path.join(splash_screen_path, image_filename))
        return images

    def rotate_image(self, random_=True):
        images = self.get_images()
        # if random mode is specified, choose a picture out of the target folder. Else switch through the pictures
        if random_:
            image_path = images[int(random.uniform(0.0, len(images)))]
        else:
            if self.image_index >= len(images):
                self.image_index = 0
            image_path = images[self.image_index]
            self.image_index += 1

        self.load_image(image_path)

