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

def getAvailableWifiNetworks() -> bool:
    maxRetry = 5
    iwlist: subprocess.Popen = NotImplemented
    SSIDs: bytes = NotImplemented
    signalQuality: bytes = NotImplemented

    for x in range(maxRetry):
        # DEBUG
        print("Scanning for WiFi... Try:", x+1)
        # using the check_output() for having the network term retrieval
        iwlist = subprocess.Popen(('iwlist','wlan0','scan'), stdout=subprocess.PIPE)
        output = iwlist.stdout
        iwlist.wait()

        print("return code:", iwlist.returncode)
        
        SSIDs = subprocess.check_output(('grep', 'ESSID'), stdin=output)
        signalQuality = subprocess.check_output(('grep', 'Quality'), stdin=output)
        

        # scanning WiFi worked, leave retry loop
        if (iwlist.returncode == 0): break
        # scanning WiFi not working. retry..
        else:
            # return false if we reach maxRetry and still getting error on wifi scanning
            if(x == (maxRetry-1)): return False
            # if not wait 200 ms
            else: time.sleep(0.2) 

    # parse ssids into list
    ssidList: list = SSIDs.decode("utf-8").splitlines()
    for elem in ssidList:
        # remove whitespaces at beginning and end
        elem = elem.strip()
        # remove ESSID: at beginning
        elem = elem.lstrip("ESSID:")
        # remove " at beginning and end
        elem =elem.strip('"')

    # parse quality into list
    signalQualityList: list = signalQuality.decode("utf-8").splitlines()
    for elem in signalQualityList:
        # remove whitespaces at beginning and end
        elem = elem.strip()
        # get quality only by removing signal level
        elem = elem.split(" ", 1)[0]

    # DEBUG print SSID and signal quality
    i = 0
    for elem in ssidList:
        print(ssidList[i], signalQualityList[i])
        i += 1

    return True