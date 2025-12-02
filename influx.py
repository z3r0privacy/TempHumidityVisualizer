import requests as r
from datetime import datetime

class InfluxClient:
    def __init__(self, url, db_name, table_name):
        self.url = url
        self.db_name = db_name
        self.table_name = table_name    

    def setup_influx(self):
        get_dbs = r.get(f"{self.url}/api/v3/configure/database", params={"format":"json"})
        get_dbs.raise_for_status()

        print(f"[*] Checking if db {self.db_name} exists")
        if self.db_name not in [db['iox::database'] for db in get_dbs.json()]:
            payload = {
                "db":self.db_name
            }
            create_db = r.post(f"{self.url}/api/v3/configure/database", json=payload)
            create_db.raise_for_status()
            print(f"[+] Created new database {self.db_name}")
        else:
            print(f"[+] db {self.db_name} exists")
        
        print(f"[*] Checking if table {self.table_name} exists")
        params = {
            "db": self.db_name, 
            "q": "SHOW TABLES"
        }
        get_tables = r.get(f"{self.url}/api/v3/query_sql", params=params)
        get_tables.raise_for_status()

        if self.table_name not in [table['table_name'] for table in get_tables.json()]:
            payload = {
                "db": self.db_name,
                "table": self.table_name, 
                "tags": ["room"], 
                "fields": [
                    {"name": "temp", "type": "float64"},
                    {"name": "hum", "type": "float64"}
                ]
            }
            create_table = r.post(f"{self.url}/api/v3/configure/table", json=payload)
            create_table.raise_for_status()
            print(f"[+] Created new table {self.table_name}")
        else:
            print(f"[+] table {self.table_name} exists")

    def ingest_to_influx(self, files):
        ingested = False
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
                influx_line += f"{self.table_name},room={name} temp={temp},hum={hum} {dt}"
            
            if influx_line:
                send = r.post(f"{self.url}/api/v3/write_lp?db={self.db_name}", data=influx_line)
                send.raise_for_status()
                print(f"[+] Sent contents of file {filename} to influx")
                ingested = True
        return ingested
