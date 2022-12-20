# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

import json
import logging
import os
import shutil
import subprocess
import threading
import time

from datetime import time as dTime
from flask import Flask, abort, jsonify, render_template, request
from waitress import serve
from HeRo.KY040 import Encoder
from rpi_ws281x import Color

from connectWifi import connectNewWifi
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
wordClock = WordClock()

# LIGHTSENSOR ####################################################################
lightSensor = AutoBrightness(wordClock)

# WEBSERVER #####################################################################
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

    # DEBUG
    print("setting:", setting)
    print ("value:", value)

    wordClock.changeSettings(setting, value)

    # make a result to respond the api request
    result = {
        'setting': request.json['setting'],
        'value': request.json['value']
    }
    return jsonify({'result': result}), 201 

@app.route('/setBrightness', methods=['POST'])
def setBrightness():
    if not request.json:
        abort(400)

    part = str(request.json['part'])
    brightness = int(request.json['value'])

    wordClock.setBrightness(brightness, part)

    # make a result to respond the api request
    result = {
        'part': request.json['part'],
        'value': request.json['value']
    }
    return jsonify({'result': result}), 201 

@app.route('/setColor', methods=['POST'])
def setColor():
    if not request.json:
        abort(400)

    part = str(request.json['part'])
    colorStr = str(request.json['value'])

    fcInts = tuple(int((colorStr.lstrip('#'))[i:i+2], 16) for i in (0, 2, 4))
    frontColor = Color(fcInts[0], fcInts[1], fcInts[2], 0)

    wordClock.setColorMode(part, ColorMode.SELECTION)
    wordClock.setColor(part, frontColor, True)

    # make a result to respond the api request
    result = {
        'part': request.json['part'],
        'value': request.json['value']
    }
    return jsonify({'result': result}), 201 

@app.route('/setColorMode', methods=['POST'])
def setColorMode():
    if not request.json:
        abort(400)

    colorMode = str(request.json['colorMode'])
    part = str(request.json['part'])

    wordClock.setColorMode(part, ColorMode[colorMode])

    # make a result to respond the api request
    result = {
        'colorMode': request.json['colorMode'],
        'part': request.json['part'],
    }
    return jsonify({'result': result}), 201 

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

    # make a result to respond the api request
    # result = {
    #     'status': request.json['status'],
    #     'part': request.json['part'],
    #     'wakeHour': request.json['wakeHour'],
    #     'wakeMin': request.json['wakeMin'],
    #     'sleepHour': request.json['sleepHour'],
    #     'sleepMin': request.json['sleepMin']
    # }
    # return jsonify({'result': result}), 201 
    return "", 201


@app.route('/getCurConfig', methods=['GET'])
def getData():
    return jsonify(json.dumps(wordClock.getCurrentConfig())), 200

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

    # make a result to respond the api request
    result = {
        'ssid': request.json['ssid'],
        'password': request.json['password']
    }
    return jsonify({'result': result}), 201 

# ENCODER ########################################################################
# create user menu for HMI
userMenu = ClockMenu(wordClock)

# create variable to store timer for detecting button on hold
timer_buttonOnHold: threading.Timer

def encoderRotationCallback(clockwise: bool):
    userMenu.handleRotation(clockwise)

    # DEBUG
    # if clockwise:
    #     print ("ENCODER: Clockwise")
    # else:
    #     print ("ENCODER: Counterclockwise")

def encoderButtonPressedCallback(pressed: bool):
    global timer_buttonOnHold 
    if pressed:
        # create new timer for detecting button on hold
        timer_buttonOnHold = threading.Timer(wordclock_config.BUTTON_HOLD_DELAY_S, encoderButtonOnHold)
        timer_buttonOnHold.start()

        # DEBUG
        # print ("ENCODER: Button pressed")
        
    else:
        # button was released befor timer has finished
        if (not timer_buttonOnHold.finished.is_set()):
            timer_buttonOnHold.cancel()
            userMenu.handleButtonPressed()

        # DEBUG
        # print ("ENCODER: Button released")

def encoderButtonOnHold():
    # DEBUG
    # print ("ENCODER: Button on hold")

    userMenu.handleButtonOnHold()
        
encoder = Encoder(  wordclock_config.PIN_CLK, wordclock_config.PIN_DT, wordclock_config.PIN_BUTTON, 
                    encoderRotationCallback, encoderButtonPressedCallback, "BCM" )

# AUTOHOTSPOT ########################################################################

PATH_AUTOHOTSPOT_SERVICE = "/etc/systemd/system/autohotspot.service"

def activateAutohotspotService():
    # check if autohotspot service already exists
    if (not os.path.isfile(PATH_AUTOHOTSPOT_SERVICE)):
        # create autohotspot service
        shutil.copy("autohotspot/autohotspot.service", PATH_AUTOHOTSPOT_SERVICE)
        # copy autohotspot script
        shutil.copy("autohotspot/autohotspot", "/usr/bin/autohotspot")
        # make the script executable 
        subprocess.run(["sudo", "chmod", "+x", "/usr/bin/autohotspot"])
        # disable service autostart
        subprocess.run(["sudo", "systemctl", "disable", "hostapd.service"])
        subprocess.run(["sudo", "systemctl", "disable", "dnsmasq.service"])
        subprocess.run(["sudo", "systemctl", "disable", "autohotspot.service"])

PATH_AUTOSTART_SERVICE = "/etc/systemd/system/heroclockstartup.service"

def activateAutostart():
     # check if autostart service already exists
    if (not os.path.isfile(PATH_AUTOSTART_SERVICE)):
        # create autostarat service
        shutil.copy("autostart/heroclockstartup.service", PATH_AUTOSTART_SERVICE)
        # copy autohoautostarat script
        shutil.copy("autostart/heroclockstartup", "/usr/bin/heroclockstartup")
        # make the script executable 
        subprocess.run(["sudo", "chmod", "+x", "/usr/bin/heroclockstartup"])
        # enable service autostart
        subprocess.run(["sudo", "systemctl", "enable", "heroclockstartup.service"])


def runAutohotspotService():
    # start autohotspot service
    subprocess.run(["sudo", "systemctl", "start", "autohotspot.service"])

    # wait for autohotspot to finish
    time.sleep(10)

    # switch either we have a hotspot or wifi connection
    result = subprocess.run(["systemctl", "is-active", "hostapd"], capture_output=True, text=True)
    resultStr = ''.join(e for e in result.stdout if e.isalnum())

    # DEBUG
    logging.debug("AUTOHOTSPOT: hostapd " + resultStr)

    if (resultStr == "active"): 
        wordClock.setWifiMode(WifiMode.ACCESS_POINT)

        # DEBUG
        logging.debug("AUTOHOTSPOT: Set AP Mode")

    elif (resultStr == "inactive"): 
        wordClock.setWifiMode(WifiMode.CLIENT)

        # DEBUG
        logging.debug("AUTOHOTSPOT: Set Clinet Mode")

        # stop timer for autohotspot
        timer_autohotspot.cancel()

        # DEBUG
        logging.info("AUTOHOTSPOT: Stop autohotspot")

# create timer for autohotspot
timer_autohotspot = RepeatableTimer(10, runAutohotspotService)

def startup():
    # install and activate autohotspot service
    activateAutohotspotService()
    # init autostart on system boot
    activateAutostart()
    # run autohotspot service
    runAutohotspotService()

    # update front and back here to pretend faster startup
    wordClock.updateTime()
    wordClock.updateBack()

    # start timer for autohotspot
    timer_autohotspot.start()
    # create and start timer for update led matrix within fix interval
    timer_updateClock = RepeatableTimer(wordclock_config.UPDATE_INTERVAL_S, wordClock.updateTime)
    timer_updateClock.start()
    # start auto brightness
    threading.Thread(target=lambda: lightSensor.run()).start()
    # start webserver
    threading.Thread(target=lambda: serve(app, host="0.0.0.0", port=5000)).start()
    #threading.Thread(target=lambda: app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)).start()

# wordclock main program
if __name__ == '__main__':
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
    print('Connect Wifi: cw')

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
            connectNewWifi("MyWifi", "***REMOVED***")
        else:
            print('command not supported.')
        
        time.sleep(1)       