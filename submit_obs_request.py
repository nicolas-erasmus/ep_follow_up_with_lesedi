#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on October 2025

Developed and tested on:

- macOS Ventura 13.7.7
- Python 3.13.5

@author: Nic Erasmus @ SAAO

"""

from aeonlib.models import SiderealTarget, Window
from aeonlib.ocs import Constraints, Location, Request, RequestGroup
from aeonlib.ocs.saao.instruments import SAAO1M0AMookodiImg
from aeonlib.ocs.saao.facility import SAAOFacility
from aeonlib.conf import Settings

from datetime import datetime, timedelta

import json
import os
import sys

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
# from email.mime.base import MIMEBase
# from email import encoders


import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("LOG.log"),
        logging.StreamHandler()
    ]
)

# Load the JSON  file with all keys
with open('key.json', 'r') as file:
    keys = json.load(file)

# Gmail Credentials
gmail_user = keys.get('gmail_user')
gmail_pass = keys.get('gmail_pass')

# SAAO OCS Credentials
ocs_api_token = keys.get('ocs_api_token')
ocs_proposal_id = keys.get('ocs_proposal_id')
ocs_settings = Settings()
ocs_settings.saao_token = ocs_api_token
logging.info(f"SAAO token set to: {ocs_settings.saao_token[:6]}...")

# People to send email alerts to:
email_addresses = keys.get('email_addresses')
# email_addresses = keys.get('email_addresses')[:1] # only Nic

def send_email(message, email_to, subject):

    # Email details
    fromx = gmail_user
    to = email_to
    msg = MIMEMultipart()
    msg['Subject'] = subject
    msg['From'] = "BRICS EP Trigger Bot"
    msg['To'] = ", ".join(to)

    # Email body
    msg.attach(MIMEText(message, 'plain'))

    #---> Modify and use this code if you also want to attach an image, I used this to attach a catalog thumbnail at the trigger RA/DEC +/- 5arcmin

    # # List of PNG images to attach
    # images_to_attach = [f"{name.replace(' ', '_')}.png" for name in target_names]
    # print(images_to_attach)
    #
    # # Attach each image to the email
    # for image_path in images_to_attach:
    #     try:
    #         with open(image_path, 'rb') as attachment_file:
    #             # Create a MIMEBase object for the attachment
    #             part = MIMEBase('application', 'octet-stream')
    #             part.set_payload(attachment_file.read())
    #             encoders.encode_base64(part)
    #             part.add_header(
    #                 'Content-Disposition',
    #                 f'attachment; filename={os.path.basename(image_path)}'
    #             )
    #             msg.attach(part)
    #     except Exception as err:
    #         logging.error(f'Error attaching file {image_path}: {err}')

    # Send the email
    try:
        logging.info(f"Sending email to: {email_addresses}")
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.ehlo()
        server.login(gmail_user, gmail_pass)
        server.sendmail(fromx, to, msg.as_string())
        server.quit()

        logging.info('Email sent!')
    except Exception as err:
        logging.error('Something went wrong with sending emails...')
        logging.error((Exception, err))

def send_observing_request_to_OCS(target_name, ra, dec, exp_time, num_exp, filt):

    saao = SAAOFacility(settings = ocs_settings)

    target = SiderealTarget(
        name=target_name,
        type="ICRS",
        ra=ra,
        dec=dec,
        proper_motion_ra=0,
        proper_motion_dec=0,
        epoch=2000,
        parallax=0,
    )

    # Observation window – for rapid response we only set the end time (has to be less than 24 hours from now)
    window = Window(
        # start=datetime.now() + timedelta(days=0),
        end=datetime.now() + timedelta(days=0.9)
    )

    # Constraints from JSON
    constraints = Constraints(
        max_airmass=1.8,
        min_lunar_distance=30,
        acceptability_threshold=90
    )

    # Build the request group
    request_name = target_name+"_"+filt[0]+"_"+filt[1]+"_"+str(exp_time)+"s×"+str(num_exp)

    saao_request = RequestGroup(
        name=request_name,
        observation_type="RAPID_RESPONSE",
        operator="SINGLE",
        proposal=ocs_proposal_id,
        ipp_value=1.05,
        requests=[
            Request(
                location=Location(telescope_class="1m0"),
                configurations=[
                    SAAO1M0AMookodiImg(
                        type="EXPOSE",
                        target=target,
                        constraints=constraints,
                        instrument_configs=[
                            SAAO1M0AMookodiImg.config_class(
                                exposure_count=num_exp,
                                exposure_time=exp_time,
                                mode="1x1HighSlowAuto",
                                rotator_mode="",   # blank in JSON; keep empty or set if needed
                                extra_params={"offset_ra": 0, "offset_dec": 0},
                                optical_elements=SAAO1M0AMookodiImg.optical_elements_class(
                                    filter=filt[0],
                                    obfilter=filt[1],
                                    slit="out",
                                    grism="out"
                                ),
                            )
                        ],
                        acquisition_config=SAAO1M0AMookodiImg.acquisition_config_class(
                            mode="AcN:OFF&Acq:ON",
                            extra_params={}
                        ),
                        guiding_config=SAAO1M0AMookodiImg.guiding_config_class(
                            mode="GUIDE ON",
                            optional=True,
                            extra_params={}
                        ),
                    )
                ],
                windows=[window],
            )
        ],
    )

    # Validate the request group
    valid, errors = saao.validate_request_group(saao_request)
    if not valid:
        logging.error("Request validation failed, not attempting to submit request. Server response: %s", errors)
        sys.exit(1)  # Quit the script with error code 1

    logging.info("Request Valid: %s", valid)
    
    response = saao.submit_request_group(saao_request)
    logging.info(response)

def main():

    target_name = "EP_trigger_test"    # string, e.g "EP251021b"
    ra = 58.8449                       # RA in decimal degrees, e.g. 58.8449
    dec = -28.1591                     # Dec in decimal degrees, e.g. -28.1591
    exp_time = 300                     # Exposure time in seconds, e.g. 300 for 5 minutes
    num_exp = 3                        # Number of exposures at the given expsure time, e.g. 3
    filt = ["r'","out"]                # Filter combination for two filter slides, OPTIONS: ["u'","out"], ["g'","out"], ["r'","out"],["i'","out"],["z'","out"] or ["out","clear"]

    import logging

    try:
        logging.info(
            "Sending observing request for %s at RA = %s, Dec = %s with %d × %d second exposure(s) in the following filter setup: %s",
            target_name, ra, dec, num_exp, exp_time, filt
        )

        send_observing_request_to_OCS(target_name, ra, dec, exp_time, num_exp, filt)

        logging.info("Observation request successful")

        email_message = (
            f"Observing request details:\n\n"
            f"{target_name}\n"
            f"RA = {ra}, Dec = {dec}\n"
            f"Number of exposures: {num_exp}\n"
            f"Exposure time: {exp_time} seconds\n"
            f"Filter setup: {filt}"
        )
        email_subject = "Automated EP follow-up for SAAO 1-m Lesedi requested"
        send_email(email_message, email_addresses, email_subject)
        
        logging.info("Done!")

    except Exception as err:
        logging.error("Something went wrong: %s", err)
        send_email(str(err), email_addresses, "Sending EP trigger to SAAO OCS failed")
    

if __name__ == "__main__":
    main()
