import os, traceback
from time import sleep
from imap import ImapService
from influx import InfluxClient
from gotify import Gotify

def query_imap(imap):
    files_to_ingest = []
    print("[*] Fetching unseen mail items... ")
    mail_ids = imap.get_unseen_mail_ids()
    mails = [imap.get_mail(_id) for _id in mail_ids]
    print(f"[+] Fetched {len(mails)} mail(s)")

    if mails:
        print(f"[*] Parsing mails and ingesting...")
        for mail in mails:
            attachments = ImapService.extract_attachments(mail)
            for name,content in attachments:
                if name.startswith("Temperatur") and name.endswith(".csv"):
                    files_to_ingest.append((name, content))

    print(f"[+] Found {len(files_to_ingest)} attachments to ingest")
    return files_to_ingest

def main():
    gotify = Gotify.get_not_used_impl()
    if "gotify_url" in os.environ:
        try:
            gotify_token = open("/run/secrets/gotify_token").read().strip()
            gotify = Gotify(os.environ['gotify_url'], gotify_token)
        except Exception as e:
            print(f"Failed to read gotify secret: {e}")
            return
        
    if "gotify_dbg" in os.environ:
        gotify.push_message("Dbg: Start", "TempHum Started")

    try:
        creds_raw = open("/run/secrets/imap_creds").read().strip().split(":")
    except Exception as e:
        print("Failed to read imap secrets: " + e)
        return
    
    imap_user = creds_raw[0]
    imap_pass = ":".join(creds_raw[1:])
    imap_server = os.environ['imap_server']
    
    imap = ImapService(imap_server, imap_user, imap_pass)
    influx = InfluxClient(os.environ['influx_url'], os.environ['influx_dbname'], os.environ['influx_tablename'])
    influx.setup_influx()

    while True:
        try:
            with imap:
                files_to_ingest = query_imap(imap)

            if influx.ingest_to_influx(files_to_ingest):
                gotify.push_message("Data successfully ingested", f"Ingested {len(files_to_ingest)} files to Influx")
        except Exception as e:
            print(f"[-] Failed to ingest data from mail to influx: {e}")
            print(traceback.format_exc())
            try:
                gotify.push_message("Failed to ingest data from mail to influx", traceback.format_exc())
            except Exception as ee:
                print(f"[-] Failed to send log to gotify: {ee}")
                print(traceback.format_exc())

        print("[*] Sleeping for 60 seconds before the next run")
        sleep(60)
    
if __name__ == "__main__":
    main()
