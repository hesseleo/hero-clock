# test how to connect to new wifi b given SSID and password

import logging
import subprocess


STR_DEFAULT_WPA_CONFIG_FILE = 'ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\ncountry=DE\nap_scan=1\nupdate_config=1\n\n' 

def connectNewWifi(str_SSID, str_Password):

    result = subprocess.run(["wpa_passphrase", str_SSID, str_Password], capture_output=True, text=True)
    str_network = result.stdout

    # DEBUG
    logging.debug("CONNECT WIFI: New Network:\n", str_network)
    
    # open wpa_supplicant config file
    text_file = open("/etc/wpa_supplicant/wpa_supplicant.conf", "w")
    # set new network config
    # text_file.write(STR_DEFAULT_WPA_CONFIG_FILE)
    text_file.write(STR_DEFAULT_WPA_CONFIG_FILE + str_network)
    # close file
    text_file.close()

    # DEBUG
    logging.debug("CONNECT WIFI: New Network set in wpa_supplicant")

    # reconfigure wifi
    result = subprocess.run(["sudo", "wpa_cli", "-i", "wlan0", "reconfigure"], capture_output=True, text=True)
    if (result.stdout != ""): logging.debug("CONNECT WIFI:" + result.stdout)
    if (result.stderr != ""): logging.error("CONNECT WIFI:" + result.stderr)

def setToDefault():
    # open wpa_supplicant config file
    text_file = open("/etc/wpa_supplicant/wpa_supplicant.conf", "w")
    # add network config
    text_file.write(STR_DEFAULT_WPA_CONFIG_FILE)
    # close file
    text_file.close()