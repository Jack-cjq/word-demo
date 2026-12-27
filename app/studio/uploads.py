"""Receive forms or a single ZIP using the same validation path."""
from email.parser import BytesParser
from email.policy import default
from settings import check
from studio.intake import archive

def files(handler,data):
    if handler.headers.get_content_type()=='multipart/form-data':
        form=BytesParser(policy=default).parsebytes(('Content-Type: '+handler.headers['Content-Type']+'\r\n\r\n').encode()+data)
        for part in form.iter_parts():
            name=part.get_filename()
            check(name,'未收到文件')
            raw=part.get_payload(decode=True)
            if name.lower().endswith('.zip'):yield from archive(raw)
            else:yield name,raw
    else:yield from archive(data)
