//<!-- Project CSS and JS -->
//  <link rel="stylesheet" href="{{ url_for('static', filename = 'app1.css') }}">

<script>
    //alert("hi");
    function fetchMission(mCode) {
      //alert(mCode);
      url = "/rc?code={mCode}";
      //url="http://127.0.0.1:5000/pfng"
      js = Get(url);
      ///parseJson(js)
      parseJson2(js)
      //alert(js);
      //document.getElementById("error").innerHTML = js;
      //alert(obj);
    }
    function Get(yourUrl) {
      var Httpreq = new XMLHttpRequest(); // a new request
      Httpreq.open("GET", yourUrl, false);
      Httpreq.send(null);
      return Httpreq.responseText;
    }
    function parseJson2(js) {
      //js=document.getElementById("txtjson").innerHTML;
      //js="{'id': 84, 'status': 'O', 'ac': 'Nilesh', 'icCode': 'ACC', 'stName': 'ACC', 'sDate': Date((2020, 6, 12), 'Qty': 20, 'bPrice': Decimal('1264.65'), 'uDate': Date((2020, 6, 23, 14, 26), 'visualDate': '2020-06-23 14:26:00', 'uPrice': Decimal('1296.85'), 'pl': 644.0, 'plp': 2.55, 'qSettle': 0, 'sPrice': Decimal('0.00'), 'BuyOrderRef': '20200612N900069910', 'SellOrderRef': '', 'remark': 0, 'invAmt': Decimal('25293.00'), 'valAmt': Decimal('25937.00')};"
      //alert(js);
      //js={stocks :[{'id': 84, 'status': 'O', 'ac': 'Nilesh', 'icCode': 'ACC', 'stName': 'ACC', 'sDate': Date(2020, 6, 12), 'Qty': 20, 'bPrice': Decimal('1264.65'), 'uDate': datetime(2020, 6, 23, 14, 26), 'visualDate': '2020-06-23 14:26:00', 'uPrice': Decimal('1296.85'), 'pl': 644.0, 'plp': 2.55, 'qSettle': 0, 'sPrice': Decimal('0.00'), 'BuyOrderRef': '20200612N900069910', 'SellOrderRef': '', 'remark': 0, 'invAmt': Decimal('25293.00'), 'valAmt': Decimal('25937.00')}]}
      //js={'id': 84}
      //alert(js.stocks[0].ac);
      //js = {}
      try {
        var myObj = JSON.parse(js);
        //alert(obj[0].ac);
        txt = "";
        for (x in myObj) {
          txt += "<tr>"
          txt += "<td>" + "fab2India" + "</td>";
          txt += "<td>" + myObj[x]["tdesc"] + "</td>";
          txt += "<td>" + myObj[x]["tdate"] + "</td>";
          txt += "<td>" + myObj[x]["tremark"] + "</td>";
          txt += "<td>" + myObj[x]["tstatus"] + "</td>";
          txt += "</tr>";
        }
        document.getElementById("row_mission").innerHTML = txt;
        //x=document.getElementById("row_mission").innerHTML;
        //alert(x);


        //document.getElementById("row_mission").innerHTML = "james bond";
        //alert(obj);
      }
      catch (err) {
        alert(err.message);
      }
    }

    function parseJson(js) {
      //js=document.getElementById("txtjson").innerHTML;
      //js="{'id': 84, 'status': 'O', 'ac': 'Nilesh', 'icCode': 'ACC', 'stName': 'ACC', 'sDate': Date((2020, 6, 12), 'Qty': 20, 'bPrice': Decimal('1264.65'), 'uDate': Date((2020, 6, 23, 14, 26), 'visualDate': '2020-06-23 14:26:00', 'uPrice': Decimal('1296.85'), 'pl': 644.0, 'plp': 2.55, 'qSettle': 0, 'sPrice': Decimal('0.00'), 'BuyOrderRef': '20200612N900069910', 'SellOrderRef': '', 'remark': 0, 'invAmt': Decimal('25293.00'), 'valAmt': Decimal('25937.00')};"
      //alert(js);
      //js={stocks :[{'id': 84, 'status': 'O', 'ac': 'Nilesh', 'icCode': 'ACC', 'stName': 'ACC', 'sDate': Date(2020, 6, 12), 'Qty': 20, 'bPrice': Decimal('1264.65'), 'uDate': datetime(2020, 6, 23, 14, 26), 'visualDate': '2020-06-23 14:26:00', 'uPrice': Decimal('1296.85'), 'pl': 644.0, 'plp': 2.55, 'qSettle': 0, 'sPrice': Decimal('0.00'), 'BuyOrderRef': '20200612N900069910', 'SellOrderRef': '', 'remark': 0, 'invAmt': Decimal('25293.00'), 'valAmt': Decimal('25937.00')}]}
      //js={'id': 84}
      //alert(js.stocks[0].ac);
      //js = {}
      try {
        var myObj = JSON.parse(js);
        //alert(obj[0].ac);
        txt = "";
        txt += "<table border='1'>";
        txt += "<tr>";
        for (y in myObj[0]) {
          //document.write(typeof(y))
          txt += "<td>" + y + "</td>";
          //alert(myObj[x][y]);
        }
        txt += "</tr>";
        for (x in myObj) {
          txt += "<tr>"
          for (y in myObj[x]) {
            txt += "<td>" + myObj[x][y] + "</td>";
          }
          txt += "</tr>";
        }
        txt += "</table>"
        document.getElementById("error").innerHTML = txt;

        //alert(obj);
      }
      catch (err) {
        alert(err.message);
      }
    }

  </script>
