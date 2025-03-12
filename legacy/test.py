import requests

proxies = \
  {'http': 'http://brd-auth-token:Xpm55UaN6B3tEHhPJb2DEkWYgSZY47yD@159.65.189.5:24000', 'https': 'http://brd-auth-token:Xpm55UaN6B3tEHhPJb2DEkWYgSZY47yD@159.65.189.5:24000'}

def alt():
    print("sending...")
    response = requests.get("https://mpv.tickets.com/api/pvodc", timeout=5)
    print("response")
    print(response.status_code)
    print(response.text[:-100])

def do():
  import requests

  cookies = {
    'mpv_consent': 'dismiss',
    'mbox': 'session#a151fd009881480a9673f6e8f4fbf084#1740415358|PC#a151fd009881480a9673f6e8f4fbf084.34_0#1803658503',
    'AMCVS_A65F776A5245B01B0A490D44%40AdobeOrg': '1',
    'AMCV_A65F776A5245B01B0A490D44%40AdobeOrg': '179643557%7CMCIDTS%7C20147%7CMCMID%7C40938374189351372564286361656245725465%7CMCOPTOUT-1740702287s%7CNONE%7CvVersion%7C5.5.0%7CMCAID%7CNONE',
    'bm_mi': '537EBFA95850A827520BF77A6ED50CB4~YAAQHr13aKFfFz6VAQAARGqDSRo2AmXSu//kActN+0zFltDvsN/tOrIDRdEYz++VjHIRhSen2ih62gzUoSdXOQQXJtWx9D9xyxMsnxTL7W/MoBdGaYv6AOn/kEJte5sRasAISr16WkHft2iGzbwAZrzUIxkRSWDHXhR2c518Q1p0DQA2jUP4nlfaHxNNEKMnF1JU72iHqWzX+OpJ3jyg55m0/dts3ekKT2Vm2lXRf0BJX/3xOIJGGyAkHfk/OrceII1fo03R3ZwHPc/My36d4WivAJFFH344BS4dTuQPTtpLL1Dd9vbc06lAnPZfb15+b1Nf2sGLWho=~1',
    'ak_bmsc': '595061E3B1C537AF8A789CEE7DF074AE~000000000000000000000000000000~YAAQHr13aAVhFz6VAQAANNeDSRrQgBat63/Ts0qfqFyacLP2ellYr0N3w7gUq3cMUS99OUL16LUdVGmg84uxsTFFqTZhI5kZEqYyVy9AC2RtKlUCCZDLPAdfnkmNR034RvL/5V4CUqIoevSaRg/WjUKFyutUYzkOeT5PuRj0IjY1/dkoSiy6NcB5eCSV0ddEaHIoprXqrM+mrvqY2R30V5AeITHTndAA24xJYghLvm6+jHZjSpgYz/SIRb/eFweAQGG85UuHLiX2/+PwijcUvdMO5rzJFv/MtCu5z1BksFcgKxOqLyR34/utkRzWVeqgjvmR/179KpIUmlPjmUm5VUeeH3siB6sl8YLztvQTMv3TOrYFbhGnB7rMgMA/q4I+8RShZgwOgfzaONsi/5IaJ5FU6PMhfc6NtMzHnnzYearUbxpoF9sduQAOpnms5173',
    'bm_sv': '225A161B56F6E33A0D8232C0675C60D4~YAAQXL13aNavP0GVAQAA5aCQSRoThSC68fTLK5EB485Y1prHcZz4QLqo/BxFW0l6fPGKvk4RTgrWRv/Ahh1R8kKK/fKo+6tsvp3jEDsxdxlKv33ul/MBFyniX3qYJaCfZJGbXPDUNsvsruWHi7TqD+3S5R0r5dY33RN8pwANB25InO8O+ZNwZVymQoaGyWEFVKtJnOKy8QAM7qmaaZbZ2/yDjQcCfwLU0EaMmhZdqd2NhyXmVvutTSoplXZGZuwzgd0=~1',
    'bm_sz': '2EE0E4CE6D5790B23B19923C8BBDDA24~YAAQXL13aNevP0GVAQAA5aCQSRqMx8WZBiKO9y9lVRBzCrGONKf11k800eIRn4s4lWCGzWr/EZ6upp3rHO284ymOhX/wqlIu17iXsQRrkLebwi1iY+oTUOa3fJKlB8V0a+dHvGo4NY4YS6NwQHjhHYdjBl0bWEjqyQgq5Lt91ISRtqu8yc6mZKDsL9uMdM2r9ArhoRz14JCCokKA3KOeZWpoxCULtiUpanQ+BZgrRYcBuuILAJTGRTQnnrGGQlpy/LNtdJWbVh2eUE5PpJjSPnGstRcba6sLDALhN/M9xGya67JE4fchWIVjKRfU7buuX+LyDl0iSEd1ZGD8dnE1JG7oWyNPVgPzaZakuy2zv4RTkvUEM2QawslryVrLC8gQyng/h5S/sr2J4U8mhygscstsDtrd78OXNoa36n80d4crCT2bFdB5FVNPZlR0vnZDdpSf/vhA+RIfKaj+s00PNopOCKdHD5pvFlrU/j90mtqLo17PKQhG8E57Jd2Lxf+MoEmElSGMK2almgNCKp5hL3t07ejD1FF9JYDreg==~3752246~4474420',
    '_abck': 'BB8BBD508F980B7A3BD946F22BCB3F90~0~YAAQXL13aMqxP0GVAQAAs0eRSQ1pOtrQC2hbiUZaLsSv1RESAq2EqfhJSLN+7MNZfa2VuQPuThBFD5MRdyai9Q/yspvMMD8KeOk3PhNryQR/WopLAB2l1kuLm/+HjE6SwxCEh6E+U4Wp8UNnuTV5tN33QIgkoXi1uzlVF0yum3Ks2ZJlbAzqiDPM8sdn/zbi5xfHxmQ/HLP4QCz96acG+GZUqe7s3URTm6rvLrYgw0qhQVITuAytjDiThDrxojUEsVr38XTgMGivA0Qe7DUtdsACM2khjcyOVSP0aUtdoOtOqBuY+Dnz1yVs523dpaQFyw4B5nd3io8fjl2BjrYM/DojZfS61UsvotrCxAse7elcQ1H1q9lY2Sg9ZOi4l4YyOW/2di0rT8jD7b8kZ8gGdbwKcV7W4p1FJBm7DEduUMNHTOydMuK/SZy3Y8d3VucTCqlejqPU/G7y+vlRmNBJZ2b5h0c1RQmi9QXAV8sE3mrij4ZOM+rF2WWBILPI26TKMctWhJ4r4xEr9hSdZo4nmQltODjDD6NW3opde7xWgrDI0qyFVJBbFSuF7dEVN3pRUs+gW9Tq8cguLNV3hxhEeCQMbQj44FstYTkLhSCf0zs8CndIp6/Iq2gnfdUOb3vNAGC0v1eiYLOCSnEIhgZwXiDxzHRdCemOBfpZ+ffK4BQge9N8PWdeja7DjMdNwFPWaiH8fq4aZRoBAioGZQ==~-1~||0||~-1',
    '_dd_s': 'logs=1&id=2024fedb-39a5-4c7e-a0a8-b9dc38783072&created=1740695116396&expire=1740696912152',
  }

  headers = {
      'accept': 'application/json',
      'accept-language': 'en-US',
      'dnt': '1',
      'priority': 'u=1, i',
      'referer': 'https://mpv.tickets.com/?agency=FSCV_SNG_MPV&orgid=45429&eventId=30935',
      'sec-ch-ua': '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
      'sec-ch-ua-mobile': '?0',
      'sec-ch-ua-platform': '"macOS"',
      'sec-fetch-dest': 'empty',
      'sec-fetch-mode': 'cors',
      'sec-fetch-site': 'same-origin',
      'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
      'x-referer': 'https://mpv.tickets.com/schedule/?agency=FSCV_SNG_MPV&orgid=45429',
      # 'cookie': 'mpv_consent=dismiss; mbox=session#a151fd009881480a9673f6e8f4fbf084#1740415358|PC#a151fd009881480a9673f6e8f4fbf084.34_0#1803658503; AMCVS_A65F776A5245B01B0A490D44%40AdobeOrg=1; AMCV_A65F776A5245B01B0A490D44%40AdobeOrg=179643557%7CMCIDTS%7C20147%7CMCMID%7C40938374189351372564286361656245725465%7CMCOPTOUT-1740702287s%7CNONE%7CvVersion%7C5.5.0%7CMCAID%7CNONE; bm_mi=537EBFA95850A827520BF77A6ED50CB4~YAAQHr13aKFfFz6VAQAARGqDSRo2AmXSu//kActN+0zFltDvsN/tOrIDRdEYz++VjHIRhSen2ih62gzUoSdXOQQXJtWx9D9xyxMsnxTL7W/MoBdGaYv6AOn/kEJte5sRasAISr16WkHft2iGzbwAZrzUIxkRSWDHXhR2c518Q1p0DQA2jUP4nlfaHxNNEKMnF1JU72iHqWzX+OpJ3jyg55m0/dts3ekKT2Vm2lXRf0BJX/3xOIJGGyAkHfk/OrceII1fo03R3ZwHPc/My36d4WivAJFFH344BS4dTuQPTtpLL1Dd9vbc06lAnPZfb15+b1Nf2sGLWho=~1; ak_bmsc=595061E3B1C537AF8A789CEE7DF074AE~000000000000000000000000000000~YAAQHr13aAVhFz6VAQAANNeDSRrQgBat63/Ts0qfqFyacLP2ellYr0N3w7gUq3cMUS99OUL16LUdVGmg84uxsTFFqTZhI5kZEqYyVy9AC2RtKlUCCZDLPAdfnkmNR034RvL/5V4CUqIoevSaRg/WjUKFyutUYzkOeT5PuRj0IjY1/dkoSiy6NcB5eCSV0ddEaHIoprXqrM+mrvqY2R30V5AeITHTndAA24xJYghLvm6+jHZjSpgYz/SIRb/eFweAQGG85UuHLiX2/+PwijcUvdMO5rzJFv/MtCu5z1BksFcgKxOqLyR34/utkRzWVeqgjvmR/179KpIUmlPjmUm5VUeeH3siB6sl8YLztvQTMv3TOrYFbhGnB7rMgMA/q4I+8RShZgwOgfzaONsi/5IaJ5FU6PMhfc6NtMzHnnzYearUbxpoF9sduQAOpnms5173; bm_sv=225A161B56F6E33A0D8232C0675C60D4~YAAQXL13aNavP0GVAQAA5aCQSRoThSC68fTLK5EB485Y1prHcZz4QLqo/BxFW0l6fPGKvk4RTgrWRv/Ahh1R8kKK/fKo+6tsvp3jEDsxdxlKv33ul/MBFyniX3qYJaCfZJGbXPDUNsvsruWHi7TqD+3S5R0r5dY33RN8pwANB25InO8O+ZNwZVymQoaGyWEFVKtJnOKy8QAM7qmaaZbZ2/yDjQcCfwLU0EaMmhZdqd2NhyXmVvutTSoplXZGZuwzgd0=~1; bm_sz=2EE0E4CE6D5790B23B19923C8BBDDA24~YAAQXL13aNevP0GVAQAA5aCQSRqMx8WZBiKO9y9lVRBzCrGONKf11k800eIRn4s4lWCGzWr/EZ6upp3rHO284ymOhX/wqlIu17iXsQRrkLebwi1iY+oTUOa3fJKlB8V0a+dHvGo4NY4YS6NwQHjhHYdjBl0bWEjqyQgq5Lt91ISRtqu8yc6mZKDsL9uMdM2r9ArhoRz14JCCokKA3KOeZWpoxCULtiUpanQ+BZgrRYcBuuILAJTGRTQnnrGGQlpy/LNtdJWbVh2eUE5PpJjSPnGstRcba6sLDALhN/M9xGya67JE4fchWIVjKRfU7buuX+LyDl0iSEd1ZGD8dnE1JG7oWyNPVgPzaZakuy2zv4RTkvUEM2QawslryVrLC8gQyng/h5S/sr2J4U8mhygscstsDtrd78OXNoa36n80d4crCT2bFdB5FVNPZlR0vnZDdpSf/vhA+RIfKaj+s00PNopOCKdHD5pvFlrU/j90mtqLo17PKQhG8E57Jd2Lxf+MoEmElSGMK2almgNCKp5hL3t07ejD1FF9JYDreg==~3752246~4474420; _abck=BB8BBD508F980B7A3BD946F22BCB3F90~0~YAAQXL13aMqxP0GVAQAAs0eRSQ1pOtrQC2hbiUZaLsSv1RESAq2EqfhJSLN+7MNZfa2VuQPuThBFD5MRdyai9Q/yspvMMD8KeOk3PhNryQR/WopLAB2l1kuLm/+HjE6SwxCEh6E+U4Wp8UNnuTV5tN33QIgkoXi1uzlVF0yum3Ks2ZJlbAzqiDPM8sdn/zbi5xfHxmQ/HLP4QCz96acG+GZUqe7s3URTm6rvLrYgw0qhQVITuAytjDiThDrxojUEsVr38XTgMGivA0Qe7DUtdsACM2khjcyOVSP0aUtdoOtOqBuY+Dnz1yVs523dpaQFyw4B5nd3io8fjl2BjrYM/DojZfS61UsvotrCxAse7elcQ1H1q9lY2Sg9ZOi4l4YyOW/2di0rT8jD7b8kZ8gGdbwKcV7W4p1FJBm7DEduUMNHTOydMuK/SZy3Y8d3VucTCqlejqPU/G7y+vlRmNBJZ2b5h0c1RQmi9QXAV8sE3mrij4ZOM+rF2WWBILPI26TKMctWhJ4r4xEr9hSdZo4nmQltODjDD6NW3opde7xWgrDI0qyFVJBbFSuF7dEVN3pRUs+gW9Tq8cguLNV3hxhEeCQMbQj44FstYTkLhSCf0zs8CndIp6/Iq2gnfdUOb3vNAGC0v1eiYLOCSnEIhgZwXiDxzHRdCemOBfpZ+ffK4BQge9N8PWdeja7DjMdNwFPWaiH8fq4aZRoBAioGZQ==~-1~||0||~-1; _dd_s=logs=1&id=2024fedb-39a5-4c7e-a0a8-b9dc38783072&created=1740695116396&expire=1740696912152',
  }

  params = {
      'eventId': '30935',
      'agency': 'FSCV_SNG_MPV',
      'orgId': '45429',
      'supportsVoucherRedemption': 'true',
      'accessible': 'false',
  }

  print('requesting...')
  response = requests.get(
      'https://mpv.tickets.com/api/pvodc/v1/events/navmap/availability/',
      params=params,
      cookies=cookies,
      headers=headers,
      proxies=proxies
  )
  print("response")
  print(response.status_code)
  print(response.text[:-100])



def main():
    session = requests.Session()

    proxy_host = "198.14.19.14"
    proxy_port = "61234"
    proxy_user = "events782"
    proxy_pass = "ee3l3NbA"

    proxy_host = "159.65.189.5"
    proxy_port = "24000"
    proxy_user = "brd-auth-token"
    proxy_pass = "Xpm55UaN6B3tEHhPJb2DEkWYgSZY47yD"

    proxy_url = f"http://{proxy_user}:{proxy_pass}@{proxy_host}:{proxy_port}"

    params = \
    {'eventId': 30935, 'agency': 'FSCV_SNG_MPV', 'orgId': 45429, 'supportsVoucherRedemption': 'true', 'accessible': 'false'}

    #headers = \
    #{'accept': 'application/json', 'accept-language': 'en-US', 'priority': 'u=1, i', 'referer': 'https://mpv.tickets.com/?agency=FSCV_SNG_MPV&orgid=45429&eventId=32901', 'sec-ch-ua': '"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"', 'sec-ch-ua-mobile': '?0', 'sec-ch-ua-platform': '"Linux"', 'sec-fetch-dest': 'empty', 'sec-fetch-mode': 'cors', 'sec-fetch-site': 'same-origin', 'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36', 'x-referer': 'https://mpv.tickets.com/schedule/?agency=FSCV_SNG_MPV&orgid=45429'}

    headers = {
      "accept": "application/json",
      "accept-language": "en-US",
      "priority": "u=1, i",
      "sec-ch-ua": "\"Not(A:Brand\";v=\"99\", \"Google Chrome\";v=\"133\", \"Chromium\";v=\"133\"",
      "sec-ch-ua-mobile": "?0",
      "sec-ch-ua-platform": "\"macOS\"",
      "sec-fetch-dest": "empty",
      "sec-fetch-mode": "cors",
      "sec-fetch-site": "same-origin",
      "x-referer": "https://mpv.tickets.com/schedule/?agency=FSCV_SNG_MPV&orgid=45429",
      "referer": "https://mpv.tickets.com/schedule/?agency=FSCV_SNG_MPV&orgid=45429"
    }

    cookies = \
    {
      '_abck': 'BB8BBD508F980B7A3BD946F22BCB3F90~0~YAAQHr13aOpoFz6VAQAAqs+GSQ3yfPGIhfl7rH2qguJdsRPF0jMsDtri176FLZWhSzGzHxwJXStLqeNDo4IzJZRZe4Ywil82mRd1acnJXvmfn65pglEMvY3r7hoHFsI/BhYPGpIf0YVXKqywjMTRiTYfzFgPF8KF1le/lXZS9KPAKVgK5Ey6VA3OIY8GZCjT9/2crhY020E0tNYaTj4SCNpSaWuTRUB/J7rG0fRlib+UdIgKdcvbxgA1lmlsO2SH7tL45Uy5HSIiEB6rQUBfbrerSihP+A7sMMKq1N5euwcV+zjalqbiTOosamnEeuWsrJlX1wdERngEG23V4rBZzuQKglyiON9V7P+hSxdzifQ5PnMePqC9kadRGpnD4Zq6NMEss3GA2d1BtrkWi6Z32wD75v01bD/d+YZvtJwOXmlFHqfUxzL6f6Dr637l5IXLCJYC70PcXlkTThazz6C4736EudyQNWlIkAjwhZoGXjvk2+20YBIuD/Dtmx4NchXlZVVHkBLSOEb6xvzvDHmiN9S51d9rsbNdP7AzoIGik96LxGf6Eg2d1yUZUciHrDKvGTDHiF9SJGegBAdHT/rC/0re8T5ikiDQ+EfyrdKVf6oh6FN+B3Qx83CB7nQqddoWBt07vxarOdX6IBJ3y3IywkCnofe4yTb8G3MyVibhsaPi6EP4pZtxNO2cm/mV9UzwD51B+T/fgXNn8LCC~-1~||0||~-1',
      'bm_sv': '225A161B56F6E33A0D8232C0675C60D4~YAAQHr13aJNoFz6VAQAAg7WGSRo9+98IzHGHu2H/eJy7PKZviEorgug//X/1ZVfAV8FQGW+Bn3v23l3YRvPeoP0/23Oc2w9V4T53cNmXzVcw/guYfMD6FwXAir2rn93pG6T9j7Q0IqALabnQ3F3Sh1fcPrJBnnptxRut4sv70rOEepHM5cqxAx8b/raGR6HAuFKDgivy0k8VyFjskfVr78AhgqjPcovIrpnItm25qYIT60V+ibfleulluyPXo6qIeoM=~1', 
      'ak_bmsc': '595061E3B1C537AF8A789CEE7DF074AE~000000000000000000000000000000~YAAQHr13aAVhFz6VAQAANNeDSRrQgBat63/Ts0qfqFyacLP2ellYr0N3w7gUq3cMUS99OUL16LUdVGmg84uxsTFFqTZhI5kZEqYyVy9AC2RtKlUCCZDLPAdfnkmNR034RvL/5V4CUqIoevSaRg/WjUKFyutUYzkOeT5PuRj0IjY1/dkoSiy6NcB5eCSV0ddEaHIoprXqrM+mrvqY2R30V5AeITHTndAA24xJYghLvm6+jHZjSpgYz/SIRb/eFweAQGG85UuHLiX2/+PwijcUvdMO5rzJFv/MtCu5z1BksFcgKxOqLyR34/utkRzWVeqgjvmR/179KpIUmlPjmUm5VUeeH3siB6sl8YLztvQTMv3TOrYFbhGnB7rMgMA/q4I+8RShZgwOgfzaONsi/5IaJ5FU6PMhfc6NtMzHnnzYearUbxpoF9sduQAOpnms5173', 
      '_dd_s': 'logs=1&id=2024fedb-39a5-4c7e-a0a8-b9dc38783072&created=1740695116396&expire=1740696458299', 
      'bm_sz': '2EE0E4CE6D5790B23B19923C8BBDDA24~YAAQHr13aJRoFz6VAQAAg7WGSRp6U5hpI/BMMiacJf1jiYdiqp9ByzHoSyt46wPrHPoQCe7tsl4p1KZDlsToWcvPEEbbmORAR/X33QbKfV6jiRI0PPhufUpPOCJmpqq3kKorCYrzAwH/2dtBG6WSXhk0iW34s5nrbY4l+CMT/IFbCUfZaDlwDMn5NqO/crVdNTKxhve6DxtlmRej1ITPUjOb8j2kM+qusFdmIno9eKm/OU6MknXweqLZVqttaAx0Y5Na6kL2oYSa90IT13l/E8V9SNYkDfGvae8qnkW0fLwtaYXFA36EkgoM1W1XbFDNheB2e0oGLkOplRKu1sZCvWZgg/RtwHUDS308wBuYr8b1jjLO3k+N3joky1AmnbSPPdeR5vmii+xtEI/0krmPoLwZdkiJrvpxYji+f62G49RhhCLQG9RKwx/nqAy9SmcFBYb8x0B4utv+KumLTOstLXxtnFnRE6mbcWxUDvTvtFCrETF5b0sCXklRrPvy6zeYyL2C~3752246~4474420',
      'mpv_consent': 'dismiss',
      'AMCVS_A65F776A5245B01B0A490D44%40AdobeOrg': '1',
      'AMCV_A65F776A5245B01B0A490D44%40AdobeOrg': '179643557%7CMCIDTS%7C20147%7CMCMID%7C40938374189351372564286361656245725465%7CMCOPTOUT-1740702287s%7CNONE%7CvVersion%7C5.5.0%7CMCAID%7CNONE',
      'bm_mi': '537EBFA95850A827520BF77A6ED50CB4~YAAQHr13aKFfFz6VAQAARGqDSRo2AmXSu//kActN+0zFltDvsN/tOrIDRdEYz++VjHIRhSen2ih62gzUoSdXOQQXJtWx9D9xyxMsnxTL7W/MoBdGaYv6AOn/kEJte5sRasAISr16WkHft2iGzbwAZrzUIxkRSWDHXhR2c518Q1p0DQA2jUP4nlfaHxNNEKMnF1JU72iHqWzX+OpJ3jyg55m0/dts3ekKT2Vm2lXRf0BJX/3xOIJGGyAkHfk/OrceII1fo03R3ZwHPc/My36d4WivAJFFH344BS4dTuQPTtpLL1Dd9vbc06lAnPZfb15+b1Nf2sGLWho=~1',
      'mbox': 'session#a151fd009881480a9673f6e8f4fbf084#1740415358|PC#a151fd009881480a9673f6e8f4fbf084.34_0#1803658503'
    }

    proxies = \
      {'http': 'http://brd-auth-token:Xpm55UaN6B3tEHhPJb2DEkWYgSZY47yD@159.65.189.5:24000', 'https': 'http://brd-auth-token:Xpm55UaN6B3tEHhPJb2DEkWYgSZY47yD@159.65.189.5:24000'}
    
    #proxies = {
    #  'http': 'http://1iocduo0gwahainavswinp:5ejdxj82n1aatcxclo5p2a@159.65.189.5:8888',
    #  'https': 'http://iocduo0gwahainavswinp:5ejdxj82n1aatcxclo5p2a@159.65.189.5:8888',
    #}

    url = "https://mpv.tickets.com/api/pvodc/v1/events/navmap/availability/?eventId=30935&agency=FSCV_SNG_MPV&orgId=45429&supportsVoucherRedemption=true&accessible=false"
    print("sending...")
    response = requests.get(
        #"https://mpv.tickets.com/api/pvodc/v1/events/navmap/availability/",
        #"https://example.com",
        url,
        #params=params,
        headers=headers,
        cookies=cookies,
        proxies=proxies,
        timeout=5
    )
    print("response")
    print(response.status_code)
    print(response.text[:-100])

    # https://mpv.tickets.com/api/pvodc/v1/events/navmap/availability/?eventId=30935&agency=FSCV_SNG_MPV&orgId=45429&supportsVoucherRedemption=true&accessible=false
    
    return

    proxies = {
      'http': proxy_url,
      'https': proxy_url
    }

    session.verify = False

    print("requesting...")
    r = requests.get("https://www.tickets.com/", proxies=proxies, timeout=4)
    print(r.text)

do()