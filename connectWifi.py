# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

import logging
import subprocess
import time


STR_DEFAULT_WPA_CONFIG_FILE = 'ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\ncountry=DE\nap_scan=1\nupdate_config=1\n\n' 

def connectNewWifi(str_SSID, str_Password):
    # try to connect to wifi
    result = subprocess.run(["nmcli", "-t", "-w", "10", "dev", "wifi", "connect", str_SSID, "password", str_Password], capture_output=True, text=True)
    str_output = result.stdout
    int_err = result.returncode
    str_err = result.stderr

    # print result for testing
    print("Result:", result)
    print("Output:", str_output)
    print("ErrorCode:", int_err)
    print("Error:", str_err)

    # ToDo: check if connection worked
    # result =
    # "Error: 802-11-wireless-security.psk: property is invalid."

    # result = 
    #"Device 'wlan0' successfully activated with '8e1422f9-1057-489a-b83e-34f2099bfba4'."


    # DEBUG
    logging.debug("CONNECT WIFI: new wifi connection created")

def setToDefault():
    # open wpa_supplicant config file
    text_file = open("/etc/wpa_supplicant/wpa_supplicant.conf", "w")
    # add network config
    text_file.write(STR_DEFAULT_WPA_CONFIG_FILE)
    # close file
    text_file.close()

def getAvailableWifiNetworks(wifiList: list) -> bool:
    maxRetry = 5
    output: str = NotImplemented

    for x in range(maxRetry):
        # DEBUG
        print("Scanning for WiFi... Try:", x+1)
        # using the check_output() for having the network term retrieval
        iwlist = subprocess.run(['iwlist','wlan0','scan'],capture_output=True, text=True)
        output: str = iwlist.stdout
        returnCode = iwlist.returncode
        
        # scanning WiFi worked, leave retry loop
        if (returnCode == 0): break
        # scanning WiFi not working. retry..
        else:
            # return error = true if we reach maxRetry and still getting error on wifi scanning
            if(x == (maxRetry-1)): return True
            # if not wait 200 ms
            else: time.sleep(0.2) 

    temp: list = output.splitlines()
    ssidList: list = list()
    signalQualityList: list = list()
    for elem in temp:
        # parse ssids into list
        if ("ESSID" in str(elem)):
            # remove whitespaces at beginning and end
            ssid = elem.strip()
            # remove ESSID: at beginning
            ssid = ssid.lstrip("ESSID:")
            # remove " at beginning and end
            ssid = ssid.strip('"')
            ssidList.append(ssid)

        # parse quality into list
        if ("Quality" in str(elem)):
            # remove whitespaces at beginning and end
            level = elem.strip()
            # get level only by removing Quality
            level = level.split(" ", 4)[3]
            # remove level= at beginning
            level = level.lstrip("level=")
            signalQualityList.append(level)

    # build wifi list to return by value
    for i in range(0, len(ssidList), 1):
        wifiList.append(ssidList[i])
        wifiList.append(signalQualityList[i])

    return False