# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

import colorsys
import getopt
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time

from datetime import time as dTime
from flask import Flask, abort, jsonify, render_template, request
from waitress import serve
from HeRo.KY040 import Encoder
from rpi_ws281x import Color

from connectWifi import connectNewWifi, getAvailableWifiNetworks
import config.wordclock_config as wordclock_config
from autoBrightness import AutoBrightness
from heroEnums import WifiMode, ColorMode
from hmiMenu import ClockMenu
from repeatableTimer import RepeatableTimer
from wordclock import WordClock

# LOGGING ########################################################################
WORKING_DIR = os.path.dirname(__file__)
logging.basicConfig(
        filename = WORKING_DIR + "/herolog.log", 
        level = logging.DEBUG, 
        format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s", 
        datefmt = "%H:%M:%S")

# WORDCLOCK ######################################################################
DEBUG = False

wordClock = WordClock()

# LIGHTSENSOR ####################################################################
#lightSensor = AutoBrightness(wordClock)

# WEBSERVER ######################################################################
app = Flask(__name__)

@app.route('/')
def render_mainPage():
    curWifiMode = wordClock.getWifiMode()
    if (curWifiMode == WifiMode.CLIENT):
        return render_template('client.html')
    elif (curWifiMode == WifiMode.ACCESS_POINT):
        return render_template('accesspoint.html')
    else:
        return render_template('error.html')

@app.route('/setSettings', methods=['POST'])
def setSettings():
    if not request.json:
        abort(400)

    setting = str(request.json['setting'])
    value = bool(request.json['value'])

    wordClock.changeSettings(setting, value)

    # respond 201 CREATED
    return "", 201

@app.route('/setBrightness', methods=['POST'])
def setBrightness():
    if not request.json:
        abort(400)

    part = str(request.json['part'])
    brightness = int(request.json['value'])

    # logging.debug(' '.join(["RECEIVED OFFSET: ", str(brightness)]))

    wordClock.setBrightness(brightness, part)

    # respond 201 CREATED
    return "", 201

@app.route('/setColor', methods=['POST'])
def setColor():
    if not request.json:
        abort(400)

    part = str(request.json['part'])
    colorHue = float(request.json['value'])
    (r, g, b) = colorsys.hsv_to_rgb((colorHue/360), 1.0, 1.0)
    R, G, B = int(255 * r), int(255 * g), int(255 * b)

    frontColor = Color(R, G, B)

    wordClock.setColorMode(ColorMode.SELECTION, part)
    wordClock.setColor(part, frontColor, True)

    # respond 201 CREATED
    return "", 201

@app.route('/setColorMode', methods=['POST'])
def setColorMode():
    if not request.json:
        abort(400)

    colorMode = str(request.json['colorMode'])
    part = str(request.json['part'])

    wordClock.setColorMode(ColorMode[colorMode], part)

    # respond 201 CREATED
    return "", 201

@app.route('/setAlarm', methods=['POST'])
def setAlarm():
    if not request.json:
        abort(400)

    status = bool(request.json['status'])
    part = str(request.json['part'])
    wakeHour = int(request.json['wakeHour'])
    wakeMin = int(request.json['wakeMin']) 
    sleepHour = int(request.json['sleepHour']) 
    sleepMin = int(request.json['sleepMin']) 

    # alarm will be activated
    if(status):
        # build wake and sleep time
        wakeTime: dTime = dTime(hour=wakeHour, minute=wakeMin)
        sleepTime: dTime = dTime(hour=sleepHour, minute=sleepMin)
        # activate alarm
        wordClock.alarmSleepWake.setAlarm(wakeTime, sleepTime, part)

    # alarm will be deactivated
    else: wordClock.alarmSleepWake.cancelAlarm()

    # respond 201 CREATED
    return "", 201


@app.route('/getCurConfig', methods=['GET'])
def getData():
    return jsonify(json.dumps(wordClock.getCurrentConfig())), 200

@app.route('/getWifiList', methods=['GET'])
def getWifiList():
    # get available networks
    availableWifiNetwork_list: list = list()
    error: bool = getAvailableWifiNetworks(availableWifiNetwork_list)

    if (error): abort(400)
    else: return jsonify(json.dumps(availableWifiNetwork_list)), 200
    
    # DEBUG print SSID and signal quality
    print("reachable wifi networks:")
    for i in range(0, len(availableWifiNetwork_list)-1, 2):
        print(availableWifiNetwork_list[i], availableWifiNetwork_list[i+1])

@app.route('/addWifi', methods=['POST'])
def addWifi():
    if not request.json:
        abort(400)

    ssid = str(request.json['ssid'])
    password = str(request.json['password'])

    # add the new wifi ond reboot the system delayd 
    # to give time for api response and setting the front led
    connectNewWifi(ssid, password)
    wordClock.setWifiScreenFinished()

    # respond 201 CREATED
    return "", 201

# ENCODER ########################################################################
# create user menu for HMI
userMenu = ClockMenu(wordClock)

# create variable to store timer for detecting button on hold
timer_buttonOnHold: threading.Timer

def encoderRotationCallback(clockwise: bool):
    userMenu.handleRotation(clockwise)

def encoderButtonPressedCallback(pressed: bool):
    global timer_buttonOnHold 
    if pressed:
        # create new timer for detecting button on hold
        timer_buttonOnHold = threading.Timer(wordclock_config.BUTTON_HOLD_DELAY_S, encoderButtonOnHold)
        timer_buttonOnHold.start()
        
    else:
        # button was released befor timer has finished
        if (not timer_buttonOnHold.finished.is_set()):
            timer_buttonOnHold.cancel()
            userMenu.handleButtonPressed()

def encoderButtonOnHold():
    userMenu.handleButtonOnHold()
        
encoder = Encoder(  wordclock_config.PIN_CLK, wordclock_config.PIN_DT, wordclock_config.PIN_BUTTON, 
                    encoderRotationCallback, encoderButtonPressedCallback, "BCM" )


# AUTOSTART HEROCLOCK ################################################################

PATH_AUTOSTART_SERVICE = "/etc/systemd/system/heroclockstartup.service"

def activateAutostart():
     # check if autostart service already exists
    if (not os.path.isfile(PATH_AUTOSTART_SERVICE)):
        # create autostarat service
        shutil.copy("autostart/heroclockstartup.service", PATH_AUTOSTART_SERVICE)
        # copy autohoautostarat script
        shutil.copy("autostart/heroclockstartup", "/usr/bin/heroclockstartup")
        # make the script executable 
        subprocess.run(["chmod", "+x", "/usr/bin/heroclockstartup"])
        # enable service autostart
        subprocess.run(["systemctl", "enable", "heroclockstartup.service"])


# HEROHOTSPOT ########################################################################

NAME_HOTSPOT = "herohotspot"
NAME_HOTSPOT_SERVICE = NAME_HOTSPOT + ".service"
PATH_HOTSPOT_SERVICE = "/etc/systemd/system/" + NAME_HOTSPOT_SERVICE
LOCAL_FOLDER_HOTSPOT = "herohotspot/"

def activateAutohotspotService():
    # check if hotspot service already exists
    if (not os.path.isfile(PATH_HOTSPOT_SERVICE)):
        # create hotspot service
        shutil.copy(LOCAL_FOLDER_HOTSPOT + NAME_HOTSPOT_SERVICE, PATH_HOTSPOT_SERVICE)
        # copy hotspot script
        shutil.copy(LOCAL_FOLDER_HOTSPOT + NAME_HOTSPOT, "/usr/bin/" + NAME_HOTSPOT)
        # make the script executable 
        subprocess.run(["chmod", "+x", "/usr/bin/" + NAME_HOTSPOT])
        # disable service autostart
        subprocess.run(["systemctl", "disable", NAME_HOTSPOT_SERVICE])

# get name of current wifi connection
def getConnectionName() -> str:
    nmcli = subprocess.run(["nmcli", "-g", "general.connection", "device", "show", "wlan0"], capture_output=True, text=True)
    return (nmcli.stdout).strip()

# check if hotspot is active
def hotspotIsActive() -> bool:
    nmcli = subprocess.run(["nmcli", "-g", "general.state", "device", "show", "wlan0"], capture_output=True, text=True)
    output: str = nmcli.stdout
    curConState = (int(output.split(" ", 2)[0]) == 100)

    if (curConState): return (getConnectionName() == NAME_HOTSPOT)
    else: return False

def runAutohotspotService():
    # start autohotspot service
    subprocess.run(["systemctl", "start", NAME_HOTSPOT_SERVICE])

    # wait for autohotspot to finish
    time.sleep(4)

    # switch either we have a hotspot or wifi connection
    hotspotState = hotspotIsActive()
    # DEBUG
    logging.debug("AUTOHOTSPOT: active=" + str(hotspotState))

    if (hotspotState): 
        wordClock.setWifiMode(WifiMode.ACCESS_POINT)
        # DEBUG
        logging.debug("AUTOHOTSPOT: Set AP Mode")

    else: 
        wordClock.setWifiMode(WifiMode.CLIENT)
        # DEBUG
        logging.debug("AUTOHOTSPOT: Set Clinet Mode")

        # stop timer for autohotspot
        if (not wordclock_config.AUTOHOTSPOT_PERMANENT):
            timer_autohotspot.cancel()
            # DEBUG
            logging.info("AUTOHOTSPOT: Stop autohotspot")

# create timer for autohotspot
timer_autohotspot = RepeatableTimer(5, runAutohotspotService)

def startup():
    # install and activate autohotspot service
    activateAutohotspotService()
    # init autostart on system boot
    activateAutostart()
    # run autohotspot service
    runAutohotspotService()

    # start timer for autohotspot
    timer_autohotspot.start()
    
    # start auto brightness
    #threading.Thread(target=lambda: lightSensor.run()).start()
    # start webserver
    if (not DEBUG):
        threading.Thread(target=lambda: serve(app, host="0.0.0.0", port=5000)).start()
    else:
        threading.Thread(target=lambda: app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)).start()

# wordclock main program
if __name__ == '__main__':

    # Remove 1st argument from the
    # list of command line arguments
    argumentList = sys.argv[1:]

    # Options
    options = "hd:"
    # Long options
    long_options = ["Help", "Debug"]

    # Parsing argument
    arguments, values = getopt.getopt(argumentList, options, long_options)
    # # checking each argument
    for currentArgument, currentValue in arguments:
        if currentArgument in ("-h", "--Help"):
            # TODO
            pass

        elif currentArgument in ("-d", "--Debug"):
            DEBUG = True

    # log application start
    logging.info("HEROCKLOCK APPLICATION: STARTUP")

    # runs startup procedure
    startup()

    # log application start
    logging.info("HEROCKLOCK APPLICATION: RUNNING")
    
    # print "menu"
    print('Press Ctrl-C to quit.')
    print('Set Brightness: b 0-255')
    print('Set FrontColor: fc 0-255-210-0')
    print('Set BackColor: bc 255-128-0-0')
    print('Get Bightness: gb')
    print('Connect Wifi: cw SSID PASWD')

    # WIFI TEST
    # get available networks
    availableWifiNetwork_list: list = list()
    error: bool = getAvailableWifiNetworks(availableWifiNetwork_list)
    # print SSID and signal quality
    print("reachable wifi networks:")
    for i in range(0, len(availableWifiNetwork_list)-1, 2):
        print(availableWifiNetwork_list[i], availableWifiNetwork_list[i+1])

    # run forever
    while True:
        inputStr = input(">>> ")

        if(inputStr.split(' ')[0]== 'b'):
            brightness = int(inputStr.split(' ')[1])
            wordClock.setBrightness(brightness, "FRONT")
        elif (inputStr.split(' ')[0] == 'fc'):
            rgbw = inputStr.split(' ')[1]
            r = int(rgbw.split('-')[0])
            g = int(rgbw.split('-')[1])
            b = int(rgbw.split('-')[2])
            w = int(rgbw.split('-')[3])
            wordClock.setColor("FRONT", Color(r,g,b,w), False)
        elif (inputStr.split(' ')[0]== 'bc'):
            rgbw = inputStr.split(' ')[1]
            r = int(rgbw.split('-')[0])
            g = int(rgbw.split('-')[1])
            b = int(rgbw.split('-')[2])
            w = int(rgbw.split('-')[3])
            wordClock.setColor("BACK", Color(r,g,b,w), False)
        elif (inputStr.split(' ')[0]== 'cw'):
            connectNewWifi(inputStr.split(' ')[1], inputStr.split(' ')[2])
        elif (inputStr.split(' ')[0]== 'exit'):
            os.system('kill %d' % os.getpid())
        else:
            print('command not supported.')
        
        time.sleep(1)       