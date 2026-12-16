# WebTurtle - To keep your website's information safe

## Installation and Use
Installing all packages in this repository will give you both the app used to test the flask extension, and the flask extension itself. To move the extension to a separate app to try it there, simply download the **flask_webturtle** folder and move it into the desired respository.

When using WebTurtle, you may configure to keep images in whatever secure folder you choose. In this repository, it is called *carapace* (named after a turtles shell). Inside carapace, separate folders are created for images and text, so that WebTurtle knows where to access certain information. Naming conventions are attempted to be kept hard to guess in case someone tries to brute force access to the information.

Junk informaiton is kept inside *incubation*. You may upload whatever you want there and serve different junk from there.

To test the application using the website that I used, simply install all packages and run:
**python -m flask --app app.py run**
This will start a local server that allows you to view the website. To actually test WebTurtle, you will be required to upload the website to a public domain, as LLM chatbots are unable to view locally hosted websites or servers. 

## Example Website
You can visit lucasstandridge.pythonanywhere.com to view and test my website that uses WebTurtle. You can give the link to the website to an LLM and prompt it to view the information, and it will give information from the *incubation* folder, isntead of *carapace*

## AI Usage
As stated in the report, AI was used to help write together validatino in config and parts of extension