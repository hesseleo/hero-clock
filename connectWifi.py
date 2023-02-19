# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

import logging
import subprocess
import time


STR_DEFAULT_WPA_CONFIG_FILE = 'ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\ncountry=DE\nap_scan=1\nupdate_config=1\n\n' 

def connectNewWifi(str_SSID, str_Password) -> int:
    # remove connection if it already exists
    _ = subprocess.run(["nmcli", "con", "delete", str_SSID])
    # try to connect to wifi
    # DEBUG
    print("Try to connect wifi...")
    result = subprocess.run(["nmcli", "-t", "-w", "10", "dev", "wifi", "connect", str_SSID, "password", str_Password, "ifname", "wlan0"], capture_output=True, text=True)
    int_err = result.returncode

    


    print("out:", result.stdout)
    print("ErrorCode:", int_err)
    print("Error:", result.stderr)

    if (int_err == 0):
        # ceck special case: password to short -> no error in result.returncode
        if (result.stdout.split(":", 2)[0] == "Error"):
            # connection failed password to short
            logging.debug("CONNECT WIFI: password to short")
            int_err = 99
            # remove created connection
            _ = subprocess.run(["nmcli", "con", "delete", str_SSID])
        else:
            # connection established correctly
            logging.debug("CONNECT WIFI: new wifi connection created")
    else:
        # connection failed e.g. password is wrong
        logging.debug("CONNECT WIFI: unknown connection error e.g. password wrong")
        # remove created connection
        _ = subprocess.run(["nmcli", "con", "delete", str_SSID])

    return int_err

   
def setToDefault():
    # delete all connections exept from herohotspot
    nmcli = subprocess.run(["nmcli", "-t", "-f", "NAME", "con", "show"],capture_output=True, text=True)
    output: str = nmcli.stdout
    temp: list = output.splitlines()
    for elem in temp:
        if (elem != "herohotspot"): _ = subprocess.run(["nmcli", "con", "delete", elem])
        

def getAvailableWifiNetworks(wifiList: list) -> bool:
    maxRetry = 5
    output: str = NotImplemented

    for x in range(maxRetry):
        # DEBUG
        print("Scanning for WiFi... Try:", x+1)
        # using the check_output() for having the network term retrieval
        nmcli = subprocess.run(["nmcli", "-t", "-f", "SSID,BARS", "dev", "wifi", "list", "--rescan", "yes", "ifname", "wlan0"],capture_output=True, text=True)
        output: str = nmcli.stdout
        returnCode = nmcli.returncode
        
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
        ssid=elem.split(":", 2)[0]
        quality=elem.split(":", 2)[1].count('*')
        if (ssid != "HeRoClock"):
            ssidList.append(ssid)
            signalQualityList.append(quality)

    # build wifi list to return by value
    for i in range(0, len(ssidList), 1):
        wifiList.append(ssidList[i])
        wifiList.append(signalQualityList[i])

    return False