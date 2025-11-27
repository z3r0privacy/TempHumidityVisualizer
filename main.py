import os, requests
from time import sleep
from imap import ImapService
from datetime import datetime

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

def setup_influx(influx_url, db_name, table_name):
    get_dbs = requests.get(f"{influx_url}/api/v3/configure/database", params={"format":"json"})
    get_dbs.raise_for_status()

    print(f"[*] Checking if db {db_name} exists")
    if db_name not in [db['iox::database'] for db in get_dbs.json()]:
        create_db = requests.post(f"{influx_url}/api/v3/configure/database", json={"db":db_name})
        create_db.raise_for_status()
        print(f"[+] Created new database {db_name}")
    else:
        print(f"[+] db {db_name} exists")
    
    print(f"[*] Checking if table {table_name} exists")
    get_tables = requests.get(f"{influx_url}/api/v3/query_sql", params={"db":db_name, "q":"SHOW TABLES"})
    get_tables.raise_for_status()
    if table_name not in [table['table_name'] for table in get_tables.json()]:
        fields = [
            {"name": "temp", "type": "float64"},
            {"name": "hum", "type": "float64"}
        ]
        create_table = requests.post(f"{influx_url}/api/v3/configure/table", json={"db":db_name, "table":table_name, "tags":["room"], "fields": fields})
        create_table.raise_for_status()
        print(f"[+] Created new table {table_name}")
    else:
        print(f"[+] table {table_name} exists")

def ingest_to_influx(influx_url, db_name, table_name, files):
    for filename, r_data in files:
        influx_line = ""
        name = filename.split("_")[0].replace(" ", "\\ ")
        content = r_data.decode().split("\n")
        for data in content[1:]:
            if not data: continue
            datas = data.strip().split(",")
            dt = int(datetime.strptime(datas[0], "%Y/%m/%d %H:%M").timestamp())
            temp = datas[1]
            hum=datas[2]
            if influx_line: influx_line += "\n"
            influx_line += f"{table_name},room={name} temp={temp},hum={hum} {dt}"
        
        if influx_line:
            print(f"[*] Sending data to influx: first 3 lines are")
            for l in influx_line.split("\n")[:3]:
                print(l)
            send = requests.post(f"{influx_url}/api/v3/write_lp?db={db_name}", data=influx_line)
            send.raise_for_status()
            print(f"[+] Sent contents of file {filename} to influx")


def main():
    try:
        creds_raw = open("/run/secrets/imap_creds").read().split(":")
    except Exception as e:
        print("Failed to read secrets: " + e)
        return
    
    imap_user = creds_raw[0]
    imap_pass = ":".join(creds_raw[1:])
    imap_server = os.environ['imap_server']
    imap = ImapService(imap_server, imap_user, imap_pass)

    setup_influx(os.environ['influx_url'], os.environ['influx_dbname'], os.environ['influx_tablename'])

    while True:
        with imap:
            files_to_ingest = query_imap(imap)

        ingest_to_influx(os.environ['influx_url'], os.environ['influx_dbname'], os.environ['influx_tablename'], files_to_ingest)

        print("[*] Sleeping for 60 seconds before the next run")
        sleep(60)
    

if __name__ == "__main__":
    main()
