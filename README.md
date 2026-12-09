# Volunteer Recording Server
Webserver to help keep track of volunteer hours.

[![Tests](https://github.com/CoolCat467/Volunteer-Recording-Server/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/CoolCat467/Volunteer-Recording-Server/actions/workflows/ci.yml)
<!-- BADGIE TIME -->

[![pre-commit.ci status](https://results.pre-commit.ci/badge/github/CoolCat467/Volunteer-Recording-Server/main.svg)](https://results.pre-commit.ci/latest/github/CoolCat467/Volunteer-Recording-Server/main)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)

<!-- END BADGIE TIME -->

On default, the web server is hosted on port `3004`.
This can be changed in the configuration file (more info below)


## Setup
Create a file named `.env` and set up the cookie secret.
```
COOKIE_SECRET=Do-not-use-this-example-key
```


## Running via Docker
Clone the repository and run the following:
```console
docker build -t volunteer-recording .
docker run --rm --env-file .env -p 8000:3004 volunteer-recording
```

This will run the project and expose it on port `8000` instead of `3004`
like default, change to whatever you need. Remember to change `3004` to
match whatever port you have the server configured to run on if you
change the configuration file. Unless you have docker bind to the public
address, use `127.0.0.1:8000` to view the site.


## Installation
```console
pip install git+https://github.com/CoolCat467/Volunteer-Recording-Server.git
```


## Run
```console
volunteer_recording_server
```
Run with `--help` to see full optional arguments list.


## Usage
Go to URL `http://<IP_of_host>:3004`, which will be shown in the console
as the server starts up.

When the server starts for the first time, it automatically creates an
administrator user named `Admin` with the last four phone number digits
`0000` and the password `admin`. Please make sure you update the
password as soon as possible to something more secure. You can change
this information in the admin edit users panel.


## Configuration
The main configuration file is saved in a folder controlled by
platformdirs, but it should be your system's application configuration
folder. The program will print it out on startup, so you can find
exactly where from there. In the config file you can change things like
what port(s) the webserver is hosted on, hypercorn configuration, and
enabling SSL support!

Create the default configuration file by running
```console
volunteer_recording_server --create-default-config
```

Important: When you run this command, the new configuration can
overwrite existing configuration files!


## Enabling SSL Support
If you would like to enable SSL support on the local network, it's a bit
tricky but it's doable, successfully tested in production, and completely free!
1) Make sure your internet router is set to have the machine running
the webserver to have a static ip address. This does not and should not be
a publicly accessible ip address.
2) Create a free account with [duckdns](https://www.duckdns.org/)
3) Add a domain with a name of your choice and set the ip to the static ip
address of the machine running the webserver.
4) Install certbot on the machine running the webserver.
(https://certbot.eff.org/instructions)
When it asks `software`, tell them `other`.
For my installation, I ended up [installing it with pip](https://pypi.org/project/certbot/).
5) Install the [certbot duckdns plugin](https://github.com/infinityofspace/certbot_dns_duckdns) for certbot
6) Either run certbot from duckdns plugin's README or run [/scripts/cert_create.sh](https://github.com/CoolCat467/Volunteer-Recording-Server/blob/main/scripts/cert_create.sh) with your details.
7) Setup autorenewal from [certbot wiki](https://eff-certbot.readthedocs.io/en/latest/using.html#setting-up-automated-renewal) or look at [/scripts/cert_renew.sh](https://github.com/CoolCat467/Volunteer-Recording-Server/blob/main/scripts/cert_renew.sh)
8) Uncomment SSL lines in the webserver configuration file (see section above) and edit as needed for your particular setup.


### Links
* Source Code - https://github.com/CoolCat467/Volunteer-Recording-Server.git
* Issues      - https://github.com/CoolCat467/Volunteer-Recording-Server/issues


### License
-----------
Code and documentation are available according to the GNU General Public License v3.0 (see [LICENSE](https://github.com/CoolCat467/Volunteer-Recording-Server/blob/HEAD/LICENSE)).
