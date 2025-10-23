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
from datetime import datetime, timedelta

import json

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
 
# People to send email alerts to:
# email_addresses = keys.get('email_addresses')
email_addresses = keys.get('email_addresses')[:1] # only Nic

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

    saao = SAAOFacility()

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
                                mode="1x1HighFastOpen",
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
    # valid, errors = saao.validate_request_group(saao_request)
    # print(errors)
    # if not valid:
    #     print("Online validation failed. Server response: %s", errors)
    # print("Request Valid:", valid)
    
#     f = open('tns_alert_spec_follow_up_template.json')
#     request_json = json.load(f)
#
#     logging.info("Request name: "+target+", Exp. Time: "+str(etime)+", RA: "+ra+", DEC: "+dec+", Request Time: "+str(time.isot))
#
#
#     ### make the changes for the specfic target ####
#     request_json['name'] = target
#     request_json['proposal'] = PROPOSAL_ID
#     request_json['requests'][0]["configurations"][0]['instrument_configs'][0]['exposure_time'] = "%0.0f"%(etime) #for the spectrum
#     request_json['requests'][0]["configurations"][0]['target']['name'] = target
#     request_json['requests'][0]["configurations"][0]['target']['ra'] = ra
#     request_json['requests'][0]["configurations"][0]['target']['dec'] = dec
#     end_time = time+TimeDelta(0.96, format='jd') # set end time ~23 hours from when tigger is received, the end time for rapid repsonse can't be more than 24h+obseravtion duration
#     request_json['requests'][0]['windows'][0]['end'] = str(end_time.iso).split(".")[0] #plus 1 day, remove decimal seconds with split command
#
#     # Submit the fully formed RequestGroup
#     response = requests.post(
#         SAAO_OCS_URL,
#         headers={'Authorization': 'Token {}'.format(API_TOKEN)},
#         json=request_json # Make sure you use json!
#     )
#
#     # Make sure the API call was successful
#     try:
#         response.raise_for_status()
#     except requests.exceptions.HTTPError as exc:
#         msg = 'API call failed: {}'.format(response.content)
#         logging.error('API call failed: {}'.format(response.content))
#         if ["target is never visible","the target is visible for a maximum"] in msg:
#             #do nothing, not a real concern
#             logging.info("target not visible, not a real concern")
#         else:
#             logging.error("something of concern went wrong with OCS request, sending Nic and email...")
#             send_email(msg+"\n\n"+target, ["nerasmus@saao.ac.za"], "TNS OCS request failure", [target])
#
#         raise exc
#
#     requestgroup_dict = response.json()  # The API will return the newly submitted requestgroup as json
#
# def main():
#
#     global url_parameters
#     global MERGE_TO_SINGLE_FILE
#     window = 24*1 #how far to look back for TNS reports in hours
#     max_mag = "17.0"
#
#     current_datetime = datetime.now()
#     current_date_time = current_datetime.strftime("%Y%m%d")
#     query_file = os.getcwd()+"/tns_search_data_" + current_date_time + '.csv'
#
#     submitted_requests = os.getcwd()+"/submitted_requests_" + current_date_time + '.csv'
#     if (os.path.exists(submitted_requests) == False):
#         logging.info("Submitted request file does not exist, creating with some header and dummy info")
#         f = open(submitted_requests, "w")
#         f.write('\"Submitted Target\",\"Submitted Date\"\n') # need to give a dummy target so file is no empty
#         f.write('dummy,'+datetime.now().strftime("%Y-%m-%d %H:%M:%S")+'\n') # need to give a dummy target so file is no empty
#         f.close()
#     else:
#         logging.info("Submitted request file for today already exists")
#
#     try:
#         os.system('rm '+query_file)
#     except Exception as err:
#         logging.error('query csv file does not exists yet for today, skipping rm')
#
#     # Update `groupid[]` to accept multiple values
#     url_parameters = {
#         "date_start[date]": (current_datetime - timedelta(hours=window)).strftime("%Y-%m-%d %H:%M"),
#         "date_end[date]": current_datetime.strftime("%Y-%m-%d %H:%M"),
#         "unclassified_at": "1",
#         # "groupid[]": ["18","24","36","48","59","60","61"], #"3":"ASAS-SN","4":"Pan-STARRS","18":"ATLAS","24":"GaiaAlerts","36":"MASTER","48":"ZTF","59":"GOTO","60":"BlackGEM","61":"MeerLICHT"
#         "discovery_mag_min": "8",
#         "discovery_mag_max": max_mag,
#         "decl_range_max": '30',
#         "format": "csv",
#         "num_page": "1000"
#     }
#
#     # Merge retrieved entries into single CSV/TSV file (0 --> NO, 1 --> YES)
#     MERGE_TO_SINGLE_FILE = 1
#     msg = 'Querying TNS with: {}'.format(url_parameters)
#     logging.info(msg)
#     search_tns()
#     msg = 'Query done.'
#     logging.info(msg)
#
#     try:
#         submitted_requests_data = ascii.read(submitted_requests)
#     except Exception as err:
#         logging.error('Could not open submitted requests csv file')
#         logging.error((Exception, err))
#         # return
#
#     try:
#         query_data = ascii.read(query_file)
#     except Exception as err:
#         logging.error('Could not open csv file, query likely empty')
#         # logging.error((Exception, err))
#         return
#
#     print(query_data)
#
#     email_header = 'Name     '+'\t'+"RA.         "+'\t'+"DEC           "+'\t'+"DMag "+'\t'"Discovery Date (UT)"+'\t'"Discoverer"+'\t'+"TNS link"+"\n\n"
#     email_msg = email_header
#     for target in query_data:
#         print(target["Name"]+'\t'+target["RA"]+'\t'+target["DEC"]+'\t'+str(target["Discovery Mag/Flux"])+'\t'+target["Discovery Date (UT)"])
#         if target["Name"] in submitted_requests_data["Submitted Target"]:
#             logging.info('Already submitted a request for {}, skipping'.format(target["Name"]))
#             continue
#
#         try:
#             exp_time = 600
#             target_coords = SkyCoord(target["RA"], target["DEC"],unit=(u.hourangle, u.deg))
#             ra_deg_string = target_coords.to_string().split()[0]
#             dec_deg_string = target_coords.to_string().split()[1]
#             time_now_utc = Time(str(datetime.utcnow()),format='iso')
#             send_observing_request_to_OCS(target["Name"],exp_time,ra_deg_string,dec_deg_string,time_now_utc)
#             f = open(submitted_requests, "a")
#             f.write(target["Name"]+','+datetime.now().strftime("%Y-%m-%d %H:%M:%S")+'\n')
#
#             email_msg = email_msg+target["Name"]+'\t'+target["RA"]+'\t'+target["DEC"]+'\t'+'{0:.2f}'.format(target["Discovery Mag/Flux"])+'\t'+target["Discovery Date (UT)"]+'\t'+str(target["Discovery Data Source/s"])+'\t'+"https://www.wis-tns.org/object/"+target["Name"].split()[1]+'\n'
#
#             #download stamp and analyse by Gemini
#             try:
#                 img = download_stamp(target_coords,target["Name"])
#                 ai_response = analyse_stamp_with_ai(target_coords,img)
#                 email_msg = email_msg+"Gemini AI Analysis of field:\n"+ai_response+"\n\n"
#             except Exception as err:
#                 logging.error('Stamp could not be created or something went wrong with AI query, adding dummy description to email')
#                 email_msg = email_msg+"Gemini AI Analysis of field: {}".format(err)+"\n\n"
#                 logging.error((Exception, err))
#
#
#             logging.info('Submitted a request for {}'.format(target["Name"]))
#         except Exception as err:
#             logging.error('Could not submit request to OCS for {}'.format(target["Name"]))
#             logging.error((Exception, err))
#             continue
#     #
#     if  email_msg == email_header: #only header
#         logging.info('no new submissions, not sending email')
#     else:
#         send_email(email_msg, email_addresses, 'TNS OCS requests',query_data["Name"])
def main():
    
    target_name = "EP_trigger_test"    # string, e.g "EP251021b"
    ra = 58.8449            # RA in decimal degrees, e.g. 58.8449
    dec = -28.1591          # Dec in decimal degrees, e.g. -28.1591
    exp_time = 300          # Exposure time in seconds, e.g. 300 for 5 minutes
    num_exp = 3             # Number of exposures at the given expsure time, e.g. 3 
    filt = ["r'","out"]     # Filter combination for two filter slides, OPTIONS: ["u'","out"], ["g'","out"], ["r'","out"],["i'","out"],["z'","out"] or ["out","clear"]       
    
    try:
        send_observing_request_to_OCS(target_name, ra, dec, exp_time, num_exp, filt)
    except Exception as err:
        print("something went wrong",err)
        # send_email(err, email_addresses, "Sending EP trigger to SAAO OCS failed")

if __name__ == "__main__":
    main()
