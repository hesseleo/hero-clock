import time

import adafruit_tsl2591
import python_tsl2591
import board


if __name__ == '__main__':
    i2c = board.I2C()
    adafruitSensor = adafruit_tsl2591.TSL2591(i2c)
    openlibSensor = python_tsl2591.tsl2591()

    while(True):
        # Read and calculate the visible light
        try:
            startTime = time.time()
            adafruitVisibleLight = round(adafruitSensor.visible / 10000)
            endTime = time.time()
            print("Adafruit:", adafruitVisibleLight)
            print("Adafruit read time:", endTime-startTime)

        except:
            print("AUTOBRIGHTNESS: error reading adafruit")

        time.sleep(0.1)

        try:
            startTime = time.time()
            openlibVisibleLight, _ = openlibSensor.get_full_luminosity()
            endTime = time.time()
            print("OpenLib:", openlibVisibleLight)
            print("OpenLib read time:", endTime-startTime)
        except:
            print("AUTOBRIGHTNESS: error reading openlib")

        time.sleep(1)

        





