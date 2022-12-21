# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

import logging
import subprocess
import time


STR_DEFAULT_WPA_CONFIG_FILE = 'ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\ncountry=DE\nap_scan=1\nupdate_config=1\n\n' 

def connectNewWifi(str_SSID, str_Password):
    result = subprocess.run(["wpa_passphrase", str_SSID, str_Password], capture_output=True, text=True)
    str_network = result.stdout
    
    # open wpa_supplicant config file
    text_file = open("/etc/wpa_supplicant/wpa_supplicant.conf", "w")
    # set new network config
    # text_file.write(STR_DEFAULT_WPA_CONFIG_FILE)
    text_file.write(STR_DEFAULT_WPA_CONFIG_FILE + str_network)
    # close file
    text_file.close()

    # DEBUG
    logging.debug("CONNECT WIFI: New Network set in wpa_supplicant")

    # reboot system delayed by 2 seconds
    result = subprocess.Popen("sleep 2 && sudo reboot", shell=True)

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

        print("return code:", returnCode)
        
        # scanning WiFi worked, leave retry loop
        if (returnCode == 0): break
        # scanning WiFi not working. retry..
        else:
            # return false if we reach maxRetry and still getting error on wifi scanning
            if(x == (maxRetry-1)): return False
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
            quality = elem.strip()
            # get quality only by removing signal level
            quality = quality.split(" ", 1)[0]
            # remove Quality= at beginning
            quality = quality.lstrip("Quality=")
            signalQualityList.append(quality)

    # DEBUG print SSID and signal quality
    i = 0
    for elem in ssidList:
        wifiList.append(ssidList[i])
        wifiList.append(signalQualityList[i])
        i += 1

    return True