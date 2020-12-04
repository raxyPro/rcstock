#this remark is for git testing
class dataTable:
    tstr = ""
    def __init__(self):
        self.tstr = "<table id='tbldt' class='table' border=1>"
        pass

    def th_begin(self):
        self.tstr += "<thead>"

    def th_end(self):
        self.tstr += "</thead class='thead-dark'>"

    def trbegin(self,id):
        self.tstr += f"<tr id='tr{id}'>"

    def trend(self):
        self.tstr += "</tr>"

    def addtd(self,tdval,tdst):
        self.tstr += f"<td contenteditable='false'> {tdval} </td>"
        #self.tstr += f"<td class='{tdst}'> {tdval} </td>"
    def addtd_tm(self,tdval,tkey,tdst):
        self.tstr += f"<td contenteditable='True' id='{tkey}' onfocusout=saveColData('{tkey}')> {tdval} </td>"
        #self.tstr += f"<td class='{tdst}'> {tdval} </td>"

    def close(self):
        self.tstr += "</table>"
        pass

class htmlpage:
    title = ""
    def __init__(self):
        pass
    def getTop(self):
        top_html = f"""
        <html>
        <head>
            <meta charset="utf-8">
            <meta http-equiv="Cache-Control" content="no-cache" />
            <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
            <meta name="description" content="">
            <meta name="author" content="Raxy James">
            <meta name="generator" content="Raxy James">
            <title>{self.title}</title>
            <!-- Bootstrap core CSS -->
            <link rel="stylesheet" href="http://localhost/p/bs-lib/css/bootstrap.min.css">
            <!-- Custom styles for this template -->
        </head>
        <body>
        """
        return top_html
    def getBot(self):
        bot_html = """
        </body>
        </html>
        """
        return bot_html
    def getNav(self):
        nav_html = """
            <span id ="HOME"></span>
            <nav class="container navbar navbar-expand bg-light sticky-top">
            <!-- Links -->
            <ul class="navbar-nav">
            <li class="nav-item border ">
            <a class="nav-link bg-dark text-white h-100" href="#HOME">Home</a>
            </li>      
            <li class="nav-item  border ml-1">
            <a class="nav-link bg-dark text-white" href="#PF-OPEN">PF (Open)</a>
            </li>
            <li class="nav-item  border ml-1">
            <a class="nav-link bg-dark text-white" href="#PF-CLOSE">PF (Closed)</a>
            </li>
            <li class="nav-item  border ml-1">
            <a class="nav-link bg-dark text-white" href="javascript:calltradebook()">Trade Book</a>
            </li>
            <li class="nav-item  border ml-1">
            <a class="nav-link bg-dark text-white" href="#TWT">Darshan Twitter</a>
            </li>
            </ul>
            </nav>
        """
        return nav_html

    def getPageHead(self):
        html = """
        <div class="container">
        <div class="bg-secondary  text-white pt-2 pb-2 pl-2 pr-2 mt-2">
        <h3>Stock Portfolio - TradeBook</h3>
        <h6 style="margin-top: 10px" id="jsCurDate">
            <!--details will be populated by javascript-->
        </h6>
        </div>
        </div>
        """
        return html


