import imaplib, email

class ImapService:

    def __init__(self, server, user, password):
        self._server = server
        self._user = user
        self._pass = password
        self.mailserver = None
        self._state = 0

    def _teardown(self):
        if self._state >= 2:
            # close selected box
            self.mailserver.close()
        if self._state >= 1:
            # logout
            self.mailserver.logout()
        self._state = 0

    def __enter__(self):
        print(f"Logging in to {self._server} with user {self._user} and pass {self._pass[:2]}***{self._pass[-2:]}")
        self.mailserver = imaplib.IMAP4_SSL(host=self._server)
        res, details = self.mailserver.login(self._user, self._pass)
        if res != "OK":
            raise Exception(f"Failed to login: {details}")
        self._state += 1
        res, details = self.mailserver.select("inbox")
        if res != "OK":
            self._teardown()
            raise Exception(f"Failed to select inbox: {details}")
        self._state += 1

    def __exit__(self, exc_type, exc_value, traceback):
        self._teardown()

    def get_unseen_mail_ids(self):
        res, details = self.mailserver.search(None, "unSeen")
        if res != "OK":
            raise Exception(f"Failed to get unread mails: {details}")
        if not details[0]:
            return []
        return details[0].split(b" ")
    
    def get_mail(self, mail_id):
        res, details = self.mailserver.fetch(mail_id, "(RFC822)")
        if res != "OK":
            raise Exception(f"Failed to fetch message {mail_id}: {details}")
        return email.message_from_bytes(details[0][1])

    @staticmethod
    def extract_attachments(email_message):
        attachments = []
        for part in email_message.walk():
            if part.get_content_maintype() == 'multipart':
                continue
            if part.get('Content-Disposition') is None:
                continue
            fileName = part.get_filename()
            if bool(fileName):
                content = part.get_payload(decode=True)
                attachments.append((fileName, content))
        return attachments
    
