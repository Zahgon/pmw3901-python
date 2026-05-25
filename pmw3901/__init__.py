import struct
import time

import gpiod
import gpiodevice
import spidev
from gpiod.line import Direction, Value

__version__ = "1.0.0"

WAIT = -1

BG_CS_FRONT_BCM = 1  # GPIO 8
BG_CS_BACK_BCM = 0   # GPIO 7

REG_ID = 0x00
REG_DATA_READY = 0x02
REG_MOTION_BURST = 0x16
REG_POWER_UP_RESET = 0x3A
REG_ORIENTATION = 0x5B
REG_RESOLUTION = 0x4E  # PAA5100 only

REG_RAWDATA_GRAB = 0x58
REG_RAWDATA_GRAB_STATUS = 0x59

OUTL = gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)


class PMW3901:
    _device_name = "PMW3901"

    def __init__(self, spi_port=0, spi_cs=1, spi_cs_gpio=None):
        self.spi_dev = spidev.SpiDev()
        self._spi_cs_gpio = None

        if spi_cs_gpio is not None:
            spi_cs = 0
            self._spi_cs_gpio = gpiodevice.get_pin(spi_cs_gpio, f"{self._device_name}_cs", OUTL)

        self.spi_dev.open(spi_port, spi_cs)
        self.spi_dev.max_speed_hz = 400000

        if spi_cs_gpio is not None:
            try:
                # TODO: Not sure this does anything but break with an OSError?
                self.spi_dev.no_cs = True
            except OSError:
                pass

        if self._spi_cs_gpio:
            self.set_pin(self._spi_cs_gpio, 0)
            time.sleep(0.05)
            self.set_pin(self._spi_cs_gpio, 1)

        self._write(REG_POWER_UP_RESET, 0x5A)
        time.sleep(0.02)
        for offset in range(5):
            self._read(REG_DATA_READY + offset)

        self._secret_sauce()

        product_id, revision = self.get_id()
        if product_id != 0x49 or revision not in (0x00, 0x01):
            raise RuntimeError(f"Invalid Product ID or Revision for PMW3901: 0x{product_id:02x}/0x{revision:02x}")
        # print("Product ID: {}".format(ID.get_product_id()))
        # print("Revision: {}".format(ID.get_revision_id()))

    def set_pin(self, pin, state):
        lines, offset = pin
        lines.set_value(offset, Value.ACTIVE if state else Value.INACTIVE)

    def get_id(self):
        """Get chip ID and revision from PMW3901."""
        pass

    def set_rotation(self, degrees=0):
        """Set orientation of PMW3901 in increments of 90 degrees.

        :param degrees: rotation in multiple of 90 degrees

        """
        if degrees == 0:
            self.set_orientation(invert_x=True, invert_y=True, swap_xy=True)
        elif degrees == 90:
            self.set_orientation(invert_x=False, invert_y=True, swap_xy=False)
        elif degrees == 180:
            self.set_orientation(invert_x=False, invert_y=False, swap_xy=True)
        elif degrees == 270:
            self.set_orientation(invert_x=True, invert_y=False, swap_xy=False)
        else:
            raise TypeError("Degrees must be one of 0, 90, 180 or 270")

    def set_orientation(self, invert_x=True, invert_y=True, swap_xy=True):
        """Set orientation of PMW3901 manually.

        Swapping is performed before flipping.

        :param invert_x: invert the X axis
        :param invert_y: invert the Y axis
        :param swap_xy: swap the X/Y axes

        """
        value = 0
        if swap_xy:
            value |= 0b10000000
        if invert_y:
            value |= 0b01000000
        if invert_x:
            value |= 0b00100000
        self._write(REG_ORIENTATION, value)

    def get_motion(self, timeout=5):
        """Get motion data from PMW3901 using burst read.

        Reads 12 bytes sequentially from the PMW3901 and validates
        motion data against the SQUAL and Shutter_Upper values.

        Returns Delta X and Delta Y indicating 2d flow direction
        and magnitude.

        :param timeout: Timeout in seconds

        """
        pass

    def get_motion_slow(self, timeout=5):
        """Get motion data from PMW3901.

        Returns Delta X and Delta Y indicating 2d flow direction
        and magnitude.

        :param timeout: Timeout in seconds

        """
        pass

    def _write(self, register, value):
        if self._spi_cs_gpio:
                self.set_pin(self._spi_cs_gpio, 0)
        self.spi_dev.xfer2([register | 0x80, value])
        if self._spi_cs_gpio:
                self.set_pin(self._spi_cs_gpio, 1)



    def _secret_sauce(self):
        """Write the secret sauce registers.

        Don't ask what these do, the datasheet refuses to explain.

        They are some proprietary calibration magic.

        """
        pass

    def frame_capture(self, timeout=10.0):
        """Capture a raw data frame.

        Warning: This is *very* slow and of limited usefulness.

        """
        pass


class PAA5100(PMW3901):
    _device_name = "PAA5100"

    def _secret_sauce(self):
        """Write the secret sauce registers for the PAA5100.

        Don't ask what these do, we'd have to make you walk the plank.

        These are some proprietary calibration magic.

        I hate this as much as you do, dear reader.

        """
        pass


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--rotation", type=int,
                        default=0, choices=[0, 90, 180, 270],
                        help="Rotation of sensor in degrees.", )
    args = parser.parse_args()
    flo = PMW3901(spi_port=0, spi_cs_gpio=BG_CS_FRONT_BCM)
    flo.set_rotation(args.rotation)
    tx = 0
    ty = 0
    try:
        while True:
            try:
                x, y = flo.get_motion()
            except RuntimeError:
                continue
            tx += x
            ty += y
            print(f"Motion: {x:03d} {y:03d} x: {tx:03d} y {ty:03d}")
            time.sleep(0.01)
    except KeyboardInterrupt:
        pass
