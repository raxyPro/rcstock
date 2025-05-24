def getTableVar():
    tbl="""
    <table border="1" class="dataframe my-table">
    <thead>
        <tr style="text-align: center;">
        <th>id</th>
        <th>ncode</th>
        <th>bcode</th>
        <th>sname</th>
        <th>sind</th>
        <th>icode</th>
        <th>iname</th>
        <th>id</th>
        <th>ncode</th>
        <th>grp</th>
        </tr>
    </thead>
    <tbody>
        <tr>
        <td>3</td>
        <td>360ONE</td>
        <td>542772</td>
        <td>360 ONE</td>
        <td>Finance &amp; Investments</td>
        <td>IIFWEA</td>
        <td>360 ONE WAM LIMITED</td>
        <td>2692</td>
        <td>360ONE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>7</td>
        <td>3MINDIA</td>
        <td>523395</td>
        <td>3M India</td>
        <td>Diversified - Large</td>
        <td>3MIND</td>
        <td>3M INDIA LIMITED</td>
        <td>2693</td>
        <td>3MINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>15</td>
        <td>ABB</td>
        <td>500002</td>
        <td>A B B</td>
        <td>Electric Equipment</td>
        <td>ABB</td>
        <td>ABB INDIA LIMITED</td>
        <td>2694</td>
        <td>ABB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>64</td>
        <td>ACC</td>
        <td>500410</td>
        <td>ACC</td>
        <td>Cement - North India</td>
        <td>ACC</td>
        <td>ACC LIMITED</td>
        <td>2695</td>
        <td>ACC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>155</td>
        <td>AIAENG</td>
        <td>532683</td>
        <td>AIA Engineering</td>
        <td>Castings &amp; Forgings</td>
        <td>AIAENG</td>
        <td>AIA ENGINEERING LTD</td>
        <td>2696</td>
        <td>AIAENG</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>293</td>
        <td>APLAPOLLO</td>
        <td>533758</td>
        <td>APL Apollo Tubes</td>
        <td>Steel - Large</td>
        <td>APLAPO</td>
        <td>APL APOLLO TUBES LIMITED</td>
        <td>2697</td>
        <td>APLAPOLLO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>417</td>
        <td>AUBANK</td>
        <td>540611</td>
        <td>AU Small Finance</td>
        <td>Banks - Private Sector</td>
        <td>AUSMA</td>
        <td>AU SMALL FINANCE BANK LTD</td>
        <td>2698</td>
        <td>AUBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>37</td>
        <td>AARTIIND</td>
        <td>524208</td>
        <td>Aarti Industries</td>
        <td>Chemicals</td>
        <td>AARIND</td>
        <td>AARTI INDUSTRIES LTD</td>
        <td>2699</td>
        <td>AARTIIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>45</td>
        <td>AAVAS</td>
        <td>541988</td>
        <td>AAVAS Financiers</td>
        <td>Finance - Housing</td>
        <td>AAVFIN</td>
        <td>AAVAS FINANCIERS LIMITED</td>
        <td>2700</td>
        <td>AAVAS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>53</td>
        <td>ABBOTINDIA</td>
        <td>500488</td>
        <td>Abbott India</td>
        <td>Pharmaceuticals - Multinational</td>
        <td>ABBIND</td>
        <td>ABBOTT INDIA LIMITED</td>
        <td>2701</td>
        <td>ABBOTINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>82</td>
        <td>ACE</td>
        <td>532762</td>
        <td>Action Const.Eq.</td>
        <td>Engineering</td>
        <td>ACTCON</td>
        <td>ACTION CONSTRUCTION EQUIPMENTS</td>
        <td>2702</td>
        <td>ACE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>85</td>
        <td>ADANIENSOL</td>
        <td>539254</td>
        <td>Adani Energy Sol</td>
        <td>Power Generation And Supply</td>
        <td>ADATRA</td>
        <td>ADANI ENERGY SOLUTIONS LIMITED</td>
        <td>2703</td>
        <td>ADANIENSOL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>86</td>
        <td>ADANIENT</td>
        <td>512599</td>
        <td>Adani Enterp.</td>
        <td>Trading</td>
        <td>ADAENT</td>
        <td>ADANI ENTERPRISES LIMITED</td>
        <td>2704</td>
        <td>ADANIENT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>87</td>
        <td>ADANIGREEN</td>
        <td>541450</td>
        <td>Adani Green</td>
        <td>Power Generation And Supply</td>
        <td>ADAGRE</td>
        <td>ADANI GREEN ENERGY LTD</td>
        <td>2705</td>
        <td>ADANIGREEN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>88</td>
        <td>ADANIPORTS</td>
        <td>532921</td>
        <td>Adani Ports</td>
        <td>Miscellaneous</td>
        <td>ADAPOR</td>
        <td>ADANI PORT AND SPECIAL ECONO</td>
        <td>2706</td>
        <td>ADANIPORTS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>89</td>
        <td>ADANIPOWER</td>
        <td>533096</td>
        <td>Adani Power</td>
        <td>Power Generation And Supply</td>
        <td>ADAPOW</td>
        <td>ADANI POWER LIMITED</td>
        <td>2707</td>
        <td>ADANIPOWER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>90</td>
        <td>ATGL</td>
        <td>542066</td>
        <td>Adani Total Gas</td>
        <td>Miscellaneous</td>
        <td>ADAGAS</td>
        <td>ADANI TOTAL GAS LIMITED</td>
        <td>2708</td>
        <td>ATGL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>91</td>
        <td>AWL</td>
        <td>543458</td>
        <td>Adani Wilmar</td>
        <td>Solvent Extraction</td>
        <td>ADAWIL</td>
        <td>ADANI WILMAR LIMITED FORTUNE</td>
        <td>2709</td>
        <td>AWL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>106</td>
        <td>ABCAPITAL</td>
        <td>540691</td>
        <td>Aditya Birla Cap</td>
        <td>Finance &amp; Investments</td>
        <td>ADICAP</td>
        <td>ADITYA BIRLA CAPITAL LIMITED</td>
        <td>2710</td>
        <td>ABCAPITAL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>105</td>
        <td>ABFRL</td>
        <td>535755</td>
        <td>Aditya Bir. Fas.</td>
        <td>Textiles - Products</td>
        <td>ADIWA1</td>
        <td>ADITYA BIRLA FASHION RETAIL 3093 ADITYA BIRLA FASHION &amp; RTL LTD</td>
        <td>2711</td>
        <td>ABFRL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>126</td>
        <td>AEGISLOG</td>
        <td>500003</td>
        <td>Aegis Logistics</td>
        <td>Trading</td>
        <td>AEGLOG</td>
        <td>AEGIS LOGISTICS LTD</td>
        <td>2712</td>
        <td>AEGISLOG</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>133</td>
        <td>AETHER</td>
        <td>543534</td>
        <td>Aether Industri.</td>
        <td>Chemicals</td>
        <td>AETIND</td>
        <td>AETHER INDUSTRIES LIMITED</td>
        <td>2713</td>
        <td>AETHER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>135</td>
        <td>AFFLE</td>
        <td>542752</td>
        <td>Affle India</td>
        <td>Computers - Software - Medium / Small</td>
        <td>AFFIND</td>
        <td>AFFLE INDIA LIMITED</td>
        <td>2714</td>
        <td>AFFLE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>162</td>
        <td>AJANTPHARM</td>
        <td>532331</td>
        <td>Ajanta Pharma</td>
        <td>Pharmaceuticals - Indian - Formulations</td>
        <td>AJAPHA</td>
        <td>AJANTA PHARMA LTD</td>
        <td>2715</td>
        <td>AJANTPHARM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>187</td>
        <td>APLLTD</td>
        <td>533573</td>
        <td>Alembic Pharma</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>ALEPHA</td>
        <td>ALEMBIC PHARMACEUTICALS LIMITE</td>
        <td>2716</td>
        <td>APLLTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>196</td>
        <td>ALKEM</td>
        <td>539523</td>
        <td>Alkem Lab</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>ALKLAB</td>
        <td>ALKEM LABORATORIES LIMITED</td>
        <td>2717</td>
        <td>ALKEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>198</td>
        <td>ALKYLAMINE</td>
        <td>506767</td>
        <td>Alkyl Amines</td>
        <td>Chemicals</td>
        <td>ALKAMI</td>
        <td>ALKYL AMINES CHEMICALS LIMITED</td>
        <td>2718</td>
        <td>ALKYLAMINE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>201</td>
        <td>ALLCARGO</td>
        <td>532749</td>
        <td>Allcargo Logist.</td>
        <td>Miscellaneous</td>
        <td>ALLLOG</td>
        <td>ALLCARGO LOGISTICS LTD</td>
        <td>2719</td>
        <td>ALLCARGO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>208</td>
        <td>ALOKINDS</td>
        <td>521070</td>
        <td>Alok Industries</td>
        <td>Textiles - Processing</td>
        <td>ALOIND</td>
        <td>ALOK INDUSTRIES LIMITED</td>
        <td>2720</td>
        <td>ALOKINDS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>222</td>
        <td>ARE&amp;M</td>
        <td>500008</td>
        <td>Amara Raja Ener.</td>
        <td>Auto Ancillaries</td>
        <td>AMARAJ</td>
        <td>AMARA RAJA ENERGY &amp; MOBILITY</td>
        <td>2721</td>
        <td>ARE&amp;M</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>230</td>
        <td>AMBER</td>
        <td>540902</td>
        <td>Amber Enterp.</td>
        <td>Electronics - Components</td>
        <td>AMBEN</td>
        <td>AMBER ENTERPRISES INDIA LTD</td>
        <td>2722</td>
        <td>AMBER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>237</td>
        <td>AMBUJACEM</td>
        <td>500425</td>
        <td>Ambuja Cements</td>
        <td>Cement - North India</td>
        <td>AMBCE</td>
        <td>AMBUJA CEMENTS LTD</td>
        <td>2723</td>
        <td>AMBUJACEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>255</td>
        <td>ANANDRATHI</td>
        <td>543415</td>
        <td>Anand Rathi Wea.</td>
        <td>Finance &amp; Investments</td>
        <td>ANARAT</td>
        <td>ANAND RATHI WEALTH LIMITED</td>
        <td>2724</td>
        <td>ANANDRATHI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>266</td>
        <td>ANGELONE</td>
        <td>543235</td>
        <td>Angel One</td>
        <td>Finance &amp; Investments</td>
        <td>ANGBRO</td>
        <td>ANGEL ONE LIMITED</td>
        <td>2725</td>
        <td>ANGELONE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>287</td>
        <td>ANURAS</td>
        <td>543275</td>
        <td>Anupam Rasayan</td>
        <td>Chemicals</td>
        <td>ANURAS</td>
        <td>ANUPAM RASAYAN INDIA LIMITED</td>
        <td>2726</td>
        <td>ANURAS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>289</td>
        <td>APARINDS</td>
        <td>532259</td>
        <td>Apar Inds.</td>
        <td>Electric Equipment</td>
        <td>APAIND</td>
        <td>APAR INDUSTRIES LIMITED</td>
        <td>2727</td>
        <td>APARINDS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>297</td>
        <td>APOLLOHOSP</td>
        <td>508869</td>
        <td>Apollo Hospitals</td>
        <td>Healthcare</td>
        <td>APOHOS</td>
        <td>APOLLO HOSPITALS ENTERPRISES L</td>
        <td>2728</td>
        <td>APOLLOHOSP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>301</td>
        <td>APOLLOTYRE</td>
        <td>500877</td>
        <td>Apollo Tyres</td>
        <td>Tyres</td>
        <td>APOTYR</td>
        <td>APOLLO TYRES LTD</td>
        <td>2729</td>
        <td>APOLLOTYRE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>306</td>
        <td>APTUS</td>
        <td>543335</td>
        <td>Aptus Value Hou.</td>
        <td>Finance - Housing</td>
        <td>APTVAL</td>
        <td>APTUS VALUE HOUSING FIN IND</td>
        <td>2730</td>
        <td>APTUS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>310</td>
        <td>ACI</td>
        <td>543657</td>
        <td>Archean Chemical</td>
        <td>Chemicals</td>
        <td>ARCCHE</td>
        <td>ARCHEAN CHEMICAL IND LIMITED</td>
        <td>2731</td>
        <td>ACI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>353</td>
        <td>ASAHIINDIA</td>
        <td>515030</td>
        <td>Asahi India Glas</td>
        <td>Glass &amp; Glass Products</td>
        <td>ASAIND</td>
        <td>ASAHI INDIA GLASS LIMITED</td>
        <td>2732</td>
        <td>ASAHIINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>371</td>
        <td>ASHOKLEY</td>
        <td>500477</td>
        <td>Ashok Leyland</td>
        <td>Automobiles - LCVs / HCVs</td>
        <td>ASHLEY</td>
        <td>ASHOK LEYLAND LTD</td>
        <td>2733</td>
        <td>ASHOKLEY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>383</td>
        <td>ASIANPAINT</td>
        <td>500820</td>
        <td>Asian Paints</td>
        <td>Paints / Varnishes</td>
        <td>ASIPAI</td>
        <td>ASIAN PAINTS INDIA LTD</td>
        <td>2734</td>
        <td>ASIANPAINT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>401</td>
        <td>ASTERDM</td>
        <td>540975</td>
        <td>Aster DM Health.</td>
        <td>Healthcare</td>
        <td>ASTDM</td>
        <td>ASTER DM HEALTHCARE LTD</td>
        <td>2735</td>
        <td>ASTERDM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>404</td>
        <td>ASTRAZEN</td>
        <td>506820</td>
        <td>Astrazeneca Phar</td>
        <td>Pharmaceuticals - Multinational</td>
        <td>ASTPHA</td>
        <td>ASTRAZENECA PHARMA INDIA LTD</td>
        <td>2736</td>
        <td>ASTRAZEN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>403</td>
        <td>ASTRAL</td>
        <td>532830</td>
        <td>Astral</td>
        <td>Plastics Products</td>
        <td>ASTPOL</td>
        <td>ASTRAL LIMITED</td>
        <td>2737</td>
        <td>ASTRAL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>414</td>
        <td>ATUL</td>
        <td>500027</td>
        <td>Atul</td>
        <td>Chemicals</td>
        <td>ATUL</td>
        <td>ATUL LIMITED</td>
        <td>2738</td>
        <td>ATUL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>422</td>
        <td>AUROPHARMA</td>
        <td>524804</td>
        <td>Aurobindo Pharma</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>AURPHA</td>
        <td>AUROBINDO PHARMA LTD</td>
        <td>2739</td>
        <td>AUROPHARMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>438</td>
        <td>AVANTIFEED</td>
        <td>512573</td>
        <td>Avanti Feeds</td>
        <td>Food - Processing - Indian</td>
        <td>AVAFEE</td>
        <td>AVANTI FEEDS LTD</td>
        <td>2740</td>
        <td>AVANTIFEED</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>441</td>
        <td>DMART</td>
        <td>540376</td>
        <td>Avenue Super.</td>
        <td>Trading</td>
        <td>AVESUP</td>
        <td>AVENUE SUPERMARTS LTD DMART</td>
        <td>2741</td>
        <td>DMART</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>455</td>
        <td>AXISBANK</td>
        <td>532215</td>
        <td>Axis Bank</td>
        <td>Banks - Private Sector</td>
        <td>AXIBAN</td>
        <td>AXIS BANK LIMITED</td>
        <td>2742</td>
        <td>AXISBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>552</td>
        <td>BEML</td>
        <td>500048</td>
        <td>BEML Ltd</td>
        <td>Engineering</td>
        <td>BEML</td>
        <td>BEML LIMITED</td>
        <td>2743</td>
        <td>BEML</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>637</td>
        <td>BLS</td>
        <td>540073</td>
        <td>BLS Internat.</td>
        <td>Computers - Software - Medium / Small</td>
        <td>BLSINT</td>
        <td>BLS INTERNATIONAL SERVICES LTD</td>
        <td>2744</td>
        <td>BLS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>690</td>
        <td>BSE</td>
        <td>None</td>
        <td>BSE</td>
        <td>Miscellaneous</td>
        <td>BSE</td>
        <td>BSE LIMITED</td>
        <td>2745</td>
        <td>BSE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>483</td>
        <td>BAJAJ-AUTO</td>
        <td>532977</td>
        <td>Bajaj Auto</td>
        <td>Automobiles - Scooters And 3 - Wheelers</td>
        <td>BAAUTO</td>
        <td>BAJAJ AUTO LIMITED</td>
        <td>2746</td>
        <td>BAJAJ-AUTO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>486</td>
        <td>BAJFINANCE</td>
        <td>500034</td>
        <td>Bajaj Finance</td>
        <td>Finance &amp; Investments</td>
        <td>BAJFI</td>
        <td>BAJAJ FINANCE LIMITED</td>
        <td>2747</td>
        <td>BAJFINANCE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>487</td>
        <td>BAJAJFINSV</td>
        <td>532978</td>
        <td>Bajaj Finserv</td>
        <td>Finance &amp; Investments</td>
        <td>BAFINS</td>
        <td>BAJAJ FINSERV LIMITED</td>
        <td>2748</td>
        <td>BAJAJFINSV</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>490</td>
        <td>BAJAJHLDNG</td>
        <td>500490</td>
        <td>Bajaj Holdings</td>
        <td>Finance &amp; Investments</td>
        <td>BAJHOL</td>
        <td>BAJAJ HOLDINGS &amp; INVESTMENT LI</td>
        <td>2749</td>
        <td>BAJAJHLDNG</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>495</td>
        <td>BALAMINES</td>
        <td>530999</td>
        <td>Balaji Amines</td>
        <td>Chemicals</td>
        <td>BALAMI</td>
        <td>BALAJI AMINES LIMITED</td>
        <td>2750</td>
        <td>BALAMINES</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>499</td>
        <td>BALKRISIND</td>
        <td>502355</td>
        <td>Balkrishna Inds</td>
        <td>Tyres</td>
        <td>BALIND</td>
        <td>BALKRISHNA INDUSTRIES LTD</td>
        <td>2751</td>
        <td>BALKRISIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>503</td>
        <td>BALRAMCHIN</td>
        <td>500038</td>
        <td>Balrampur Chini</td>
        <td>Sugar</td>
        <td>BALCHI</td>
        <td>BALRAMPUR CHINI MILLS LTD</td>
        <td>2752</td>
        <td>BALRAMCHIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>512</td>
        <td>BANDHANBNK</td>
        <td>541153</td>
        <td>Bandhan Bank</td>
        <td>Banks - Private Sector</td>
        <td>BANBAN</td>
        <td>BANDHAN BANK LIMITED</td>
        <td>2753</td>
        <td>BANDHANBNK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>515</td>
        <td>BANKBARODA</td>
        <td>532134</td>
        <td>Bank of Baroda</td>
        <td>Banks - Public Sector</td>
        <td>BANBAR</td>
        <td>BANK OF BARODA</td>
        <td>2754</td>
        <td>BANKBARODA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>516</td>
        <td>BANKINDIA</td>
        <td>532149</td>
        <td>Bank of India</td>
        <td>Banks - Public Sector</td>
        <td>BANIND</td>
        <td>BANK OF INDIA</td>
        <td>2755</td>
        <td>BANKINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>517</td>
        <td>MAHABANK</td>
        <td>532525</td>
        <td>Bank of Maha</td>
        <td>Banks - Public Sector</td>
        <td>BANMAH</td>
        <td>BANK OF MAHARASHTRA</td>
        <td>2756</td>
        <td>MAHABANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>534</td>
        <td>BATAINDIA</td>
        <td>500043</td>
        <td>Bata India</td>
        <td>Leather / Leather Products</td>
        <td>BATIND</td>
        <td>BATA INDIA LIMITED</td>
        <td>2757</td>
        <td>BATAINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>537</td>
        <td>BAYERCROP</td>
        <td>506285</td>
        <td>Bayer Crop Sci.</td>
        <td>Pesticides / Agrochemicals - Multinational</td>
        <td>BAYIND</td>
        <td>BAYER CROPSCIENCE LIMITED</td>
        <td>2758</td>
        <td>BAYERCROP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>558</td>
        <td>BERGEPAINT</td>
        <td>509480</td>
        <td>Berger Paints</td>
        <td>Paints / Varnishes</td>
        <td>BERPAI</td>
        <td>BERGER PAINTS INDIA LTD</td>
        <td>2759</td>
        <td>BERGEPAINT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>584</td>
        <td>BDL</td>
        <td>541143</td>
        <td>Bharat Dynamics</td>
        <td>Engineering</td>
        <td>BHADYN</td>
        <td>BHARAT DYNAMICS LIMITED</td>
        <td>2760</td>
        <td>BDL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>585</td>
        <td>BEL</td>
        <td>500049</td>
        <td>Bharat Electron</td>
        <td>Electronics - Components</td>
        <td>BHAELE</td>
        <td>BHARAT ELECTRONICS LTD</td>
        <td>2761</td>
        <td>BEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>586</td>
        <td>BHARATFORG</td>
        <td>500493</td>
        <td>Bharat Forge</td>
        <td>Castings &amp; Forgings</td>
        <td>BHAFOR</td>
        <td>BHARAT FORGE LIMITED</td>
        <td>2762</td>
        <td>BHARATFORG</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>465</td>
        <td>BHEL</td>
        <td>500103</td>
        <td>B H E L</td>
        <td>Electric Equipment</td>
        <td>BHEL</td>
        <td>BHARAT HEAVY ELECTRICALS LTD</td>
        <td>2763</td>
        <td>BHEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>468</td>
        <td>BPCL</td>
        <td>500547</td>
        <td>B P C L</td>
        <td>Refineries</td>
        <td>BHAPET</td>
        <td>BHARAT PETROLEUM CORPN LTD</td>
        <td>2764</td>
        <td>BPCL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>597</td>
        <td>BHARTIARTL</td>
        <td>532454</td>
        <td>Bharti Airtel</td>
        <td>Telecommunications - Service Provider</td>
        <td>BHAAIR</td>
        <td>BHARTI AIRTEL LTD</td>
        <td>2765</td>
        <td>BHARTIARTL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>609</td>
        <td>BIKAJI</td>
        <td>543653</td>
        <td>Bikaji Foods</td>
        <td>Food - Processing - Indian</td>
        <td>BIKFOO</td>
        <td>BIKAJI FOODS INT LIMITED</td>
        <td>2766</td>
        <td>BIKAJI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>617</td>
        <td>BIOCON</td>
        <td>532523</td>
        <td>Biocon</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>BIOCON</td>
        <td>BIOCON LIMITED</td>
        <td>2767</td>
        <td>BIOCON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>621</td>
        <td>BIRLACORPN</td>
        <td>500335</td>
        <td>Birla Corpn.</td>
        <td>Cement - North India</td>
        <td>BIRCOR</td>
        <td>BIRLA CORPORATION LTD</td>
        <td>2768</td>
        <td>BIRLACORPN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>623</td>
        <td>BSOFT</td>
        <td>532400</td>
        <td>Birlasoft Ltd</td>
        <td>Computers - Software - Medium / Small</td>
        <td>KPITEC</td>
        <td>BIRLASOFT LIMITED</td>
        <td>2769</td>
        <td>BSOFT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>641</td>
        <td>BLUEDART</td>
        <td>526612</td>
        <td>Blue Dart Expres</td>
        <td>Couriers</td>
        <td>BLUDAR</td>
        <td>BLUE DART EXPRESS LTD</td>
        <td>2770</td>
        <td>BLUEDART</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>645</td>
        <td>BLUESTARCO</td>
        <td>500067</td>
        <td>Blue Star</td>
        <td>Air-conditioners</td>
        <td>BLUSTA</td>
        <td>BLUE STAR LTD</td>
        <td>2771</td>
        <td>BLUESTARCO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>653</td>
        <td>BBTC</td>
        <td>501425</td>
        <td>Bombay Burmah</td>
        <td>Auto Ancillaries</td>
        <td>BOMBUR</td>
        <td>BOMBAY BURMAH TRADING CORPN L</td>
        <td>2772</td>
        <td>BBTC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>664</td>
        <td>BORORENEW</td>
        <td>502219</td>
        <td>Borosil Renew.</td>
        <td>Glass &amp; Glass Products</td>
        <td>BORGLA</td>
        <td>BOROSIL RENEWABLES LIMITED</td>
        <td>2773</td>
        <td>BORORENEW</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>666</td>
        <td>BOSCHLTD</td>
        <td>500530</td>
        <td>Bosch</td>
        <td>Auto Ancillaries</td>
        <td>BOSLIM</td>
        <td>BOSCH LIMITED</td>
        <td>2774</td>
        <td>BOSCHLTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>678</td>
        <td>BRIGADE</td>
        <td>532929</td>
        <td>Brigade Enterpr.</td>
        <td>Construction</td>
        <td>BRIENT</td>
        <td>BRIGADE ENTERPRISES LIMITED</td>
        <td>2775</td>
        <td>BRIGADE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>685</td>
        <td>BRITANNIA</td>
        <td>500825</td>
        <td>Britannia Inds.</td>
        <td>Food - Processing - MNC</td>
        <td>BRIIND</td>
        <td>BRITANNIA INDUSTRIES LTD</td>
        <td>2776</td>
        <td>BRITANNIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>701</td>
        <td>MAPMYINDIA</td>
        <td>543425</td>
        <td>C.E. Info System</td>
        <td>Computers - Software - Medium / Small</td>
        <td>CEINFO</td>
        <td>CEINFO SYSTEMS LTD MAPMYINDIA</td>
        <td>2777</td>
        <td>MAPMYINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>741</td>
        <td>CCL</td>
        <td>519600</td>
        <td>CCL Products</td>
        <td>Tea</td>
        <td>CCLPRO</td>
        <td>CCL PRODUCTS INDIA LIMITED</td>
        <td>2778</td>
        <td>CCL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>765</td>
        <td>CESC</td>
        <td>500084</td>
        <td>CESC</td>
        <td>Power Generation And Supply</td>
        <td>CESC</td>
        <td>CESC LIMITED</td>
        <td>2779</td>
        <td>CESC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>767</td>
        <td>CGPOWER</td>
        <td>500093</td>
        <td>CG Power &amp; Ind</td>
        <td>Electric Equipment</td>
        <td>CROGRE</td>
        <td>CG POWER AND IND SOLUTIONS LTD</td>
        <td>2780</td>
        <td>CGPOWER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>809</td>
        <td>CIEINDIA</td>
        <td>532756</td>
        <td>CIE Automotive</td>
        <td>Castings &amp; Forgings</td>
        <td>MAHCIE</td>
        <td>CIE AUTOMOTIVE INDIA LIMITED</td>
        <td>2781</td>
        <td>CIEINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>913</td>
        <td>CRISIL</td>
        <td>500092</td>
        <td>CRISIL</td>
        <td>Miscellaneous</td>
        <td>CRISIL</td>
        <td>CRISIL LIMITED</td>
        <td>2782</td>
        <td>CRISIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>920</td>
        <td>CSBBANK</td>
        <td>542867</td>
        <td>CSB Bank</td>
        <td>Banks - Private Sector</td>
        <td>CSBBAN</td>
        <td>CSB BANK LIMITED</td>
        <td>2783</td>
        <td>CSBBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>708</td>
        <td>CAMPUS</td>
        <td>543523</td>
        <td>Campus Activewe.</td>
        <td>Leather / Leather Products</td>
        <td>CAMACT</td>
        <td>CAMPUS ACTIVEWEAR LIMITED</td>
        <td>2784</td>
        <td>CAMPUS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>710</td>
        <td>CANFINHOME</td>
        <td>511196</td>
        <td>Can Fin Homes</td>
        <td>Finance - Housing</td>
        <td>CANHOM</td>
        <td>CAN FIN HOMES LTD</td>
        <td>2785</td>
        <td>CANFINHOME</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>711</td>
        <td>CANBK</td>
        <td>532483</td>
        <td>Canara Bank</td>
        <td>Banks - Public Sector</td>
        <td>CANBAN</td>
        <td>CANARA BANK</td>
        <td>2786</td>
        <td>CANBK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>721</td>
        <td>CAPLIPOINT</td>
        <td>524742</td>
        <td>Caplin Point Lab</td>
        <td>Pharmaceuticals - Indian - Formulations</td>
        <td>CAPPOI</td>
        <td>CAPLIN POINT LABORATORIES LTD</td>
        <td>2787</td>
        <td>CAPLIPOINT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>722</td>
        <td>CGCL</td>
        <td>531595</td>
        <td>Capri Global</td>
        <td>Finance &amp; Investments</td>
        <td>CAPGLO</td>
        <td>CAPRI GLOBAL CAPITAL LIMITED</td>
        <td>2788</td>
        <td>CGCL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>729</td>
        <td>CARBORUNIV</td>
        <td>513375</td>
        <td>Carborundum Uni.</td>
        <td>Abrasives And Grinding Wheels</td>
        <td>CARUNI</td>
        <td>CARBORUNDUM UNIVERSAL LTD</td>
        <td>2789</td>
        <td>CARBORUNIV</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>738</td>
        <td>CASTROLIND</td>
        <td>500870</td>
        <td>Castrol India</td>
        <td>Chemicals</td>
        <td>CASIND</td>
        <td>CASTROL INDIA LIMITED</td>
        <td>2790</td>
        <td>CASTROLIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>743</td>
        <td>CEATLTD</td>
        <td>500878</td>
        <td>CEAT</td>
        <td>Tyres</td>
        <td>CEAT</td>
        <td>CEAT LIMITED</td>
        <td>2791</td>
        <td>CEATLTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>753</td>
        <td>CELLO</td>
        <td>544012</td>
        <td>Cello World</td>
        <td>Trading</td>
        <td>CELWOR</td>
        <td>CELLO WORLD LTD</td>
        <td>2792</td>
        <td>CELLO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>756</td>
        <td>CENTRALBK</td>
        <td>532885</td>
        <td>Central Bank</td>
        <td>Banks - Public Sector</td>
        <td>CENBAN</td>
        <td>CENTRAL BANK OF INDIA</td>
        <td>2793</td>
        <td>CENTRALBK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>697</td>
        <td>CDSL</td>
        <td>None</td>
        <td>C D S L</td>
        <td>Miscellaneous</td>
        <td>CDSL</td>
        <td>CENTRAL DEPOSITORY SER IND LTD</td>
        <td>2794</td>
        <td>CDSL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>761</td>
        <td>CENTURYPLY</td>
        <td>532548</td>
        <td>Century Plyboard</td>
        <td>Miscellaneous</td>
        <td>CENPLY</td>
        <td>CENTURY PLYBOARDS (INDIA) LTD</td>
        <td>2795</td>
        <td>CENTURYPLY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>762</td>
        <td>CENTURYTEX</td>
        <td>500040</td>
        <td>Century Textiles</td>
        <td>Paper</td>
        <td>CENTEX</td>
        <td>CENTURY TEXTILES &amp; INDUSTRIES</td>
        <td>2796</td>
        <td>CENTURYTEX</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>763</td>
        <td>CERA</td>
        <td>532443</td>
        <td>Cera Sanitary.</td>
        <td>Ceramics - Tiles / Sanitaryware</td>
        <td>CERSAN</td>
        <td>CERA SANITARYWARE LIMITED</td>
        <td>2797</td>
        <td>CERA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>769</td>
        <td>CHALET</td>
        <td>542399</td>
        <td>Chalet Hotels</td>
        <td>Hotels</td>
        <td>CHAHOT</td>
        <td>CHALET HOTELS LIMITED</td>
        <td>2798</td>
        <td>CHALET</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>774</td>
        <td>CHAMBLFERT</td>
        <td>500085</td>
        <td>Chambal Fert.</td>
        <td>Fertilizers</td>
        <td>CHAFER</td>
        <td>CHAMBAL FERTILISERS &amp; CHEMICAL</td>
        <td>2799</td>
        <td>CHAMBLFERT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>791</td>
        <td>CHEMPLASTS</td>
        <td>543336</td>
        <td>Chemplast Sanmar</td>
        <td>Chemicals</td>
        <td>CHESAN</td>
        <td>CHEMPLAST SANMAR LTD</td>
        <td>2800</td>
        <td>CHEMPLASTS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>699</td>
        <td>CHENNPETRO</td>
        <td>500110</td>
        <td>C P C L</td>
        <td>Refineries</td>
        <td>CHEPET</td>
        <td>CHENNAI PETROLEUM CORPORATION</td>
        <td>2801</td>
        <td>CHENNPETRO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>801</td>
        <td>CHOLAHLDNG</td>
        <td>504973</td>
        <td>Chola Financial</td>
        <td>Finance &amp; Investments</td>
        <td>TUBINV</td>
        <td>CHOLAMANDALAM FIN HOLDINGS LTD</td>
        <td>2802</td>
        <td>CHOLAHLDNG</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>802</td>
        <td>CHOLAFIN</td>
        <td>511243</td>
        <td>Cholaman.Inv.&amp;Fn</td>
        <td>Finance &amp; Investments</td>
        <td>CHOINV</td>
        <td>CHOLAMANDALAM INVESTMENT AND F</td>
        <td>2803</td>
        <td>CHOLAFIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>818</td>
        <td>CIPLA</td>
        <td>500087</td>
        <td>Cipla</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>CIPLA</td>
        <td>CIPLA LIMITED</td>
        <td>2804</td>
        <td>CIPLA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>825</td>
        <td>CUB</td>
        <td>532210</td>
        <td>City Union Bank</td>
        <td>Banks - Private Sector</td>
        <td>CITUNI</td>
        <td>CITY UNION BANK LTD</td>
        <td>2805</td>
        <td>CUB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>831</td>
        <td>CLEAN</td>
        <td>543318</td>
        <td>Clean Science</td>
        <td>Chemicals</td>
        <td>CLESCI</td>
        <td>CLEAN SCIENCE AND TECHNOLOGY</td>
        <td>2806</td>
        <td>CLEAN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>838</td>
        <td>COALINDIA</td>
        <td>533278</td>
        <td>Coal India</td>
        <td>Mining / Minerals / Metals</td>
        <td>COALIN</td>
        <td>COAL INDIA LIMITED</td>
        <td>2807</td>
        <td>COALINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>843</td>
        <td>COCHINSHIP</td>
        <td>540678</td>
        <td>Cochin Shipyard</td>
        <td>Miscellaneous</td>
        <td>COCSHI</td>
        <td>COCHIN SHIPYARD LIMITED</td>
        <td>2808</td>
        <td>COCHINSHIP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>845</td>
        <td>COFORGE</td>
        <td>532541</td>
        <td>Coforge</td>
        <td>Computers - Software - Medium / Small</td>
        <td>NIITEC</td>
        <td>COFORGE LIMITED</td>
        <td>2809</td>
        <td>COFORGE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>847</td>
        <td>COLPAL</td>
        <td>500830</td>
        <td>Colgate-Palmoliv</td>
        <td>Personal Care - Multinational</td>
        <td>COLPAL</td>
        <td>COLGATE-PALMOLIVE (INDIA) LTD</td>
        <td>2810</td>
        <td>COLPAL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>709</td>
        <td>CAMS</td>
        <td>543232</td>
        <td>Cams Services</td>
        <td>Miscellaneous</td>
        <td>COMAGE</td>
        <td>COMPUTER AGE MANAGEMENT SERV</td>
        <td>2811</td>
        <td>CAMS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>862</td>
        <td>CONCORDBIO</td>
        <td>543960</td>
        <td>Concord Biotech</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>CONBIO</td>
        <td>CONCORD BIOTECH LIMITED</td>
        <td>2812</td>
        <td>CONCORDBIO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>876</td>
        <td>CONCOR</td>
        <td>531344</td>
        <td>Container Corpn.</td>
        <td>Miscellaneous</td>
        <td>CONCOR</td>
        <td>CONTAINER CORPORATION OF INDIA</td>
        <td>2813</td>
        <td>CONCOR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>887</td>
        <td>COROMANDEL</td>
        <td>506395</td>
        <td>Coromandel Inter</td>
        <td>Fertilizers</td>
        <td>CORINT</td>
        <td>COROMANDEL INTERNATIONAL LIMIT</td>
        <td>2814</td>
        <td>COROMANDEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>896</td>
        <td>CRAFTSMAN</td>
        <td>543276</td>
        <td>Craftsman Auto</td>
        <td>Auto Ancillaries</td>
        <td>CRAAUT</td>
        <td>CRAFTSMAN AUTOMATION LIMITED</td>
        <td>2815</td>
        <td>CRAFTSMAN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>907</td>
        <td>CREDITACC</td>
        <td>541770</td>
        <td>CreditAcc. Gram.</td>
        <td>Finance &amp; Investments</td>
        <td>CREGRA</td>
        <td>CREDITACCESS GRAMEEN LIMITED</td>
        <td>2816</td>
        <td>CREDITACC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>915</td>
        <td>CROMPTON</td>
        <td>539876</td>
        <td>Crompton Gr. Con</td>
        <td>Electric Equipment</td>
        <td>CROGR</td>
        <td>CROMPTON GREAVES CONS ELEC LTD</td>
        <td>2817</td>
        <td>CROMPTON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>925</td>
        <td>CUMMINSIND</td>
        <td>500480</td>
        <td>Cummins India</td>
        <td>Engines</td>
        <td>CUMIND</td>
        <td>CUMMINS INDIA LTD</td>
        <td>2818</td>
        <td>CUMMINSIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>932</td>
        <td>CYIENT</td>
        <td>532175</td>
        <td>Cyient</td>
        <td>Computers - Software - Medium / Small</td>
        <td>CYILIM</td>
        <td>CYIENT LIMITED</td>
        <td>2819</td>
        <td>CYIENT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>966</td>
        <td>DCMSHRIRAM</td>
        <td>523367</td>
        <td>DCM Shriram</td>
        <td>Diversified - Mega</td>
        <td>DCMSHR</td>
        <td>DCM SHRIRAM LIMITED</td>
        <td>2820</td>
        <td>DCMSHRIRAM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1066</td>
        <td>DLF</td>
        <td>532868</td>
        <td>DLF</td>
        <td>Construction</td>
        <td>DLFLIM</td>
        <td>DLF LIMITED</td>
        <td>2821</td>
        <td>DLF</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1077</td>
        <td>DOMS</td>
        <td>544045</td>
        <td>Doms Industries</td>
        <td>Printing &amp; Stationery</td>
        <td>DOMIND</td>
        <td>DOMS INDUSTRIES LIMITED</td>
        <td>2822</td>
        <td>DOMS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>940</td>
        <td>DABUR</td>
        <td>500096</td>
        <td>Dabur India</td>
        <td>Personal Care - Indian</td>
        <td>DABIND</td>
        <td>DABUR INDIA LTD</td>
        <td>2823</td>
        <td>DABUR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>945</td>
        <td>DALBHARAT</td>
        <td>542216</td>
        <td>Dalmia BharatLtd</td>
        <td>Cement - South India</td>
        <td>ODICEM</td>
        <td>DALMIA BHARAT LIMITED</td>
        <td>2824</td>
        <td>DALBHARAT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>954</td>
        <td>DATAPATTNS</td>
        <td>543428</td>
        <td>Data Pattern</td>
        <td>Electronics - Components</td>
        <td>DATPAT</td>
        <td>DATA PATTERNS INDIA LIMITED</td>
        <td>2825</td>
        <td>DATAPATTNS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>991</td>
        <td>DEEPAKFERT</td>
        <td>500645</td>
        <td>Deepak Fertiliz.</td>
        <td>Chemicals</td>
        <td>DEEFER</td>
        <td>DEEPAK FERTILIZERS &amp;PETROCHEMI</td>
        <td>2826</td>
        <td>DEEPAKFERT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>992</td>
        <td>DEEPAKNTR</td>
        <td>506401</td>
        <td>Deepak Nitrite</td>
        <td>Chemicals</td>
        <td>DEENIT</td>
        <td>DEEPAK NITRITE LIMITED</td>
        <td>2827</td>
        <td>DEEPAKNTR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>995</td>
        <td>DELHIVERY</td>
        <td>543529</td>
        <td>Delhivery</td>
        <td>Miscellaneous</td>
        <td>DELLIM</td>
        <td>DELHIVERY LIMITED</td>
        <td>2828</td>
        <td>DELHIVERY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1008</td>
        <td>DEVYANI</td>
        <td>543330</td>
        <td>Devyani Intl.</td>
        <td>Hotels</td>
        <td>DEVIN</td>
        <td>DEVYANI INTERNATIONAL LIMITED</td>
        <td>2829</td>
        <td>DEVYANI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1061</td>
        <td>DIVISLAB</td>
        <td>532488</td>
        <td>Divi's Lab.</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs</td>
        <td>DIVLAB</td>
        <td>DIVIS LABORATORIES LIMITED</td>
        <td>2830</td>
        <td>DIVISLAB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1064</td>
        <td>DIXON</td>
        <td>540699</td>
        <td>Dixon Technolog.</td>
        <td>Electronics - Consumer</td>
        <td>DIXTEC</td>
        <td>DIXON TECHNOLOGIES INDIA LTD</td>
        <td>2831</td>
        <td>DIXON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1080</td>
        <td>LALPATHLAB</td>
        <td>539524</td>
        <td>Dr Lal Pathlabs</td>
        <td>Healthcare</td>
        <td>DRLAL</td>
        <td>DR. LAL PATHLABS LIMITED</td>
        <td>2832</td>
        <td>LALPATHLAB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1082</td>
        <td>DRREDDY</td>
        <td>500124</td>
        <td>Dr Reddy's Labs</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>DRREDD</td>
        <td>DR REDDYS LABORATORIES LTD</td>
        <td>2833</td>
        <td>DRREDDY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1137</td>
        <td>EIDPARRY</td>
        <td>500125</td>
        <td>EID Parry</td>
        <td>Sugar</td>
        <td>EIDPAR</td>
        <td>EID PARRY (INDIA) LTD</td>
        <td>2835</td>
        <td>EIDPARRY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1139</td>
        <td>EIHOTEL</td>
        <td>500840</td>
        <td>EIH</td>
        <td>Hotels</td>
        <td>EIHLIM</td>
        <td>EIH LIMITED</td>
        <td>2836</td>
        <td>EIHOTEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1200</td>
        <td>EPL</td>
        <td>500135</td>
        <td>EPL Ltd</td>
        <td>Packaging</td>
        <td>ESSPRO</td>
        <td>EPL LIMITED</td>
        <td>2837</td>
        <td>EPL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1120</td>
        <td>EASEMYTRIP</td>
        <td>543272</td>
        <td>Easy Trip Plann.</td>
        <td>Travel Agencies</td>
        <td>EASTRI</td>
        <td>EASY TRIP PLANNERS LIMITED</td>
        <td>2838</td>
        <td>EASEMYTRIP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1136</td>
        <td>EICHERMOT</td>
        <td>505200</td>
        <td>Eicher Motors</td>
        <td>Automobiles - Motorcycles / Mopeds</td>
        <td>EICMOT</td>
        <td>EICHER MOTORS LTD</td>
        <td>2839</td>
        <td>EICHERMOT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1151</td>
        <td>ELECON</td>
        <td>505700</td>
        <td>Elecon Engg.Co</td>
        <td>Engineering</td>
        <td>ELEENG</td>
        <td>ELECON ENGINEERING COLTD</td>
        <td>2840</td>
        <td>ELECON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1158</td>
        <td>ELGIEQUIP</td>
        <td>522074</td>
        <td>Elgi Equipments</td>
        <td>Compressors / Drilling Equipment</td>
        <td>ELGEQU</td>
        <td>ELGI EQUIPMENTS LTD</td>
        <td>2841</td>
        <td>ELGIEQUIP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1166</td>
        <td>EMAMILTD</td>
        <td>531162</td>
        <td>Emami</td>
        <td>Personal Care - Indian</td>
        <td>EMALIM</td>
        <td>EMAMI LIMITED</td>
        <td>2842</td>
        <td>EMAMILTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1184</td>
        <td>ENDURANCE</td>
        <td>540153</td>
        <td>Endurance Tech.</td>
        <td>Auto Ancillaries</td>
        <td>ENDTEC</td>
        <td>ENDURANCE TECHNOLOGIES LIMITED</td>
        <td>2843</td>
        <td>ENDURANCE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1188</td>
        <td>ENGINERSIN</td>
        <td>532178</td>
        <td>Engineers India</td>
        <td>Engineering - Turnkey Services</td>
        <td>ENGIND</td>
        <td>ENGINEERS INDIA LTD</td>
        <td>2844</td>
        <td>ENGINERSIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1205</td>
        <td>EQUITASBNK</td>
        <td>543243</td>
        <td>Equitas Sma. Fin</td>
        <td>Banks - Private Sector</td>
        <td>EQUSMA</td>
        <td>EQUITAS SMALL FINANCE BANK LTD</td>
        <td>2845</td>
        <td>EQUITASBNK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1207</td>
        <td>ERIS</td>
        <td>540596</td>
        <td>ERIS Lifescience</td>
        <td>Pharmaceuticals - Indian - Formulations</td>
        <td>ERILIF</td>
        <td>ERIS LIFESCIENCES LIMITED</td>
        <td>2846</td>
        <td>ERIS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1215</td>
        <td>ESCORTS</td>
        <td>500495</td>
        <td>Escorts Kubota</td>
        <td>Automobiles - Tractors</td>
        <td>ESCORT</td>
        <td>ESCORTS KUBOTA LIMITED</td>
        <td>2847</td>
        <td>ESCORTS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1246</td>
        <td>EXIDEIND</td>
        <td>500086</td>
        <td>Exide Inds.</td>
        <td>Auto Ancillaries</td>
        <td>EXIIND</td>
        <td>EXIDE INDUSTRIES LTD</td>
        <td>2848</td>
        <td>EXIDEIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1261</td>
        <td>FDC</td>
        <td>531599</td>
        <td>FDC</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>FDC</td>
        <td>FDC LIMITED</td>
        <td>2849</td>
        <td>FDC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1324</td>
        <td>NYKAA</td>
        <td>543384</td>
        <td>FSN E-Commerce</td>
        <td>Trading</td>
        <td>FSNECO</td>
        <td>FSN ECOMMERCE VENTURES NYKAA</td>
        <td>2850</td>
        <td>NYKAA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1264</td>
        <td>FEDERALBNK</td>
        <td>500469</td>
        <td>Federal Bank</td>
        <td>Banks - Private Sector</td>
        <td>FEDBAN</td>
        <td>FEDERAL BANK LTD</td>
        <td>2851</td>
        <td>FEDERALBNK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1251</td>
        <td>FACT</td>
        <td>590024</td>
        <td>F A C T</td>
        <td>Fertilizers</td>
        <td>FACT</td>
        <td>FERTILIZERS AND CHEMICALS TRAV</td>
        <td>2852</td>
        <td>FACT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1278</td>
        <td>FINEORG</td>
        <td>541557</td>
        <td>Fine Organic</td>
        <td>Chemicals</td>
        <td>FINORG</td>
        <td>FINE ORGANIC INDUSTRIES LTD</td>
        <td>2853</td>
        <td>FINEORG</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1283</td>
        <td>FINCABLES</td>
        <td>500144</td>
        <td>Finolex Cables</td>
        <td>Cables - Power</td>
        <td>FINCAB</td>
        <td>FINOLEX CABLES LTD</td>
        <td>2854</td>
        <td>FINCABLES</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1284</td>
        <td>FINPIPE</td>
        <td>500940</td>
        <td>Finolex Inds.</td>
        <td>Plastics Products</td>
        <td>FININD</td>
        <td>FINOLEX INDUSTRIES LTD</td>
        <td>2855</td>
        <td>FINPIPE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1287</td>
        <td>FSL</td>
        <td>532809</td>
        <td>Firstsour.Solu.</td>
        <td>Computers - Software - Medium / Small</td>
        <td>FIRSOU</td>
        <td>FIRSTSOURCE SOLUTIONS LTD</td>
        <td>2856</td>
        <td>FSL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1289</td>
        <td>FIVESTAR</td>
        <td>543663</td>
        <td>Five-Star Bus.Fi</td>
        <td>Finance &amp; Investments</td>
        <td>FIVSTA</td>
        <td>FIVE STAR BUSINESS FINANCE LTD</td>
        <td>2857</td>
        <td>FIVESTAR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1307</td>
        <td>FORTIS</td>
        <td>532843</td>
        <td>Fortis Health.</td>
        <td>Healthcare</td>
        <td>FORHEA</td>
        <td>FORTIS HEALTHCARE LIMITED</td>
        <td>2858</td>
        <td>FORTIS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1356</td>
        <td>GAIL</td>
        <td>532155</td>
        <td>GAIL (India)</td>
        <td>Miscellaneous</td>
        <td>GAIL</td>
        <td>GAIL (INDIA) LIMITED</td>
        <td>2859</td>
        <td>GAIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1467</td>
        <td>GMMPFAUDLR</td>
        <td>505255</td>
        <td>GMM Pfaudler</td>
        <td>Engineering</td>
        <td>GUJMAC</td>
        <td>GMM PFAUDLER LTD</td>
        <td>2860</td>
        <td>GMMPFAUDLR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1468</td>
        <td>GMRINFRA</td>
        <td>532754</td>
        <td>GMR Airports Inf</td>
        <td>Miscellaneous</td>
        <td>GMRINF</td>
        <td>GMR AIRPORTS INFRASTRUCTURE</td>
        <td>2861</td>
        <td>GMRINFRA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1384</td>
        <td>GRSE</td>
        <td>542011</td>
        <td>Garden Reach Sh.</td>
        <td>Miscellaneous</td>
        <td>GARREA</td>
        <td>GARDEN REACH SHIPBUILD ENG LTD</td>
        <td>2862</td>
        <td>GRSE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1416</td>
        <td>GICRE</td>
        <td>540755</td>
        <td>General Insuranc</td>
        <td>Finance &amp; Investments</td>
        <td>GIC</td>
        <td>GENERAL INSURANCE CORP INDIA</td>
        <td>2863</td>
        <td>GICRE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1436</td>
        <td>GILLETTE</td>
        <td>507815</td>
        <td>Gillette India</td>
        <td>Personal Care - Multinational</td>
        <td>GILIND</td>
        <td>GILLETTE INDIA LTD</td>
        <td>2864</td>
        <td>GILLETTE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1444</td>
        <td>GLAND</td>
        <td>543245</td>
        <td>Gland Pharma</td>
        <td>Pharmaceuticals - Indian - Formulations</td>
        <td>GLAPH</td>
        <td>GLAND PHARMA LIMITED</td>
        <td>2865</td>
        <td>GLAND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1445</td>
        <td>GLAXO</td>
        <td>500660</td>
        <td>Glaxosmi. Pharma</td>
        <td>Pharmaceuticals - Multinational</td>
        <td>GLAPHA</td>
        <td>GLAXOSMITHKLINE PHARMACEUTICAL</td>
        <td>2866</td>
        <td>GLAXO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1447</td>
        <td>GLS</td>
        <td>543322</td>
        <td>Glenmark Life</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>GLELIF</td>
        <td>GLENMARK LIFE SCIENCES LIMITED</td>
        <td>2867</td>
        <td>GLS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1448</td>
        <td>GLENMARK</td>
        <td>532296</td>
        <td>Glenmark Pharma.</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>GLEPHA</td>
        <td>GLENMARK PHARMACEUTICALS LTD</td>
        <td>2868</td>
        <td>GLENMARK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1452</td>
        <td>MEDANTA</td>
        <td>543654</td>
        <td>Global Health</td>
        <td>Healthcare</td>
        <td>GLOHEA</td>
        <td>GLOBAL HEALTH LIMITED</td>
        <td>2869</td>
        <td>MEDANTA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1477</td>
        <td>GPIL</td>
        <td>532734</td>
        <td>Godawari Power</td>
        <td>Steel - Large</td>
        <td>GODPOW</td>
        <td>GODAWARI POWER AND ISPAT LTD</td>
        <td>2870</td>
        <td>GPIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1478</td>
        <td>GODFRYPHLP</td>
        <td>500163</td>
        <td>Godfrey Phillips</td>
        <td>Cigarettes</td>
        <td>GODPHI</td>
        <td>GODFREY PHILLIPS INDIA LIMITED</td>
        <td>2871</td>
        <td>GODFRYPHLP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1481</td>
        <td>GODREJCP</td>
        <td>532424</td>
        <td>Godrej Consumer</td>
        <td>Personal Care - Indian</td>
        <td>GODCON</td>
        <td>GODREJ CONSUMER PRODUCTS LTD</td>
        <td>2872</td>
        <td>GODREJCP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1482</td>
        <td>GODREJIND</td>
        <td>500164</td>
        <td>Godrej Industrie</td>
        <td>Chemicals</td>
        <td>GODIND</td>
        <td>GODREJ INDUSTRIES LIMITED</td>
        <td>2873</td>
        <td>GODREJIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1483</td>
        <td>GODREJPROP</td>
        <td>533150</td>
        <td>Godrej Propert.</td>
        <td>Construction</td>
        <td>GODPRO</td>
        <td>GODREJ PROPERTIES LIMITED</td>
        <td>2874</td>
        <td>GODREJPROP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1521</td>
        <td>GRANULES</td>
        <td>532482</td>
        <td>Granules India</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>GRANUL</td>
        <td>GRANULES INDIA LIMITED</td>
        <td>2875</td>
        <td>GRANULES</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1523</td>
        <td>GRAPHITE</td>
        <td>509488</td>
        <td>Graphite India</td>
        <td>Electrodes - Graphites</td>
        <td>CAREVE</td>
        <td>GRAPHITE INDIA LIMITED</td>
        <td>2876</td>
        <td>GRAPHITE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1524</td>
        <td>GRASIM</td>
        <td>500300</td>
        <td>Grasim Inds</td>
        <td>Textiles - Manmade</td>
        <td>GRASIM</td>
        <td>GRASIM INDUSTRIES LIMITED</td>
        <td>2877</td>
        <td>GRASIM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1407</td>
        <td>GESHIP</td>
        <td>500620</td>
        <td>GE Shipping Co</td>
        <td>Shipping</td>
        <td>GESHIP</td>
        <td>GREAT EASTERN SHIPPING CO LTD</td>
        <td>2878</td>
        <td>GESHIP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1540</td>
        <td>GRINDWELL</td>
        <td>506076</td>
        <td>Grindwell Norton</td>
        <td>Abrasives And Grinding Wheels</td>
        <td>GRINOR</td>
        <td>GRINDWELL NORTON LTD</td>
        <td>2879</td>
        <td>GRINDWELL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1561</td>
        <td>GAEL</td>
        <td>524226</td>
        <td>Guj. Ambuja Exp</td>
        <td>Miscellaneous</td>
        <td>GUJAE</td>
        <td>GUJARAT AMBUJA EXPORTS LIMITED</td>
        <td>2880</td>
        <td>GAEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1577</td>
        <td>FLUOROCHEM</td>
        <td>542812</td>
        <td>Gujarat Fluoroch</td>
        <td>Chemicals</td>
        <td>GUJFLU</td>
        <td>GUJARAT FLUOROCHEMICALS LTD</td>
        <td>2881</td>
        <td>FLUOROCHEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1578</td>
        <td>GUJGASLTD</td>
        <td>539336</td>
        <td>Gujarat Gas</td>
        <td>Miscellaneous</td>
        <td>GUJGA</td>
        <td>GUJARAT GAS LIMITED</td>
        <td>2882</td>
        <td>GUJGASLTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1341</td>
        <td>GMDCLTD</td>
        <td>532181</td>
        <td>G M D C</td>
        <td>Mining / Minerals / Metals</td>
        <td>GUJMI</td>
        <td>GUJARAT MINERAL DEVELOPMENT CO</td>
        <td>2883</td>
        <td>GMDCLTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1343</td>
        <td>GNFC</td>
        <td>500670</td>
        <td>G N F C</td>
        <td>Chemicals</td>
        <td>GNFC</td>
        <td>GUJARAT NARMADA FER &amp; CHEM LTD</td>
        <td>2884</td>
        <td>GNFC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1560</td>
        <td>GPPL</td>
        <td>533248</td>
        <td>Guj Pipavav Port</td>
        <td>Miscellaneous</td>
        <td>GUJPPL</td>
        <td>GUJARAT PIPAVAV PORT LIMITED</td>
        <td>2885</td>
        <td>GPPL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1346</td>
        <td>GSFC</td>
        <td>500690</td>
        <td>G S F C</td>
        <td>Fertilizers</td>
        <td>GSFC</td>
        <td>GUJARAT STATE FERTILIZERS &amp; CH</td>
        <td>2886</td>
        <td>GSFC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1574</td>
        <td>GSPL</td>
        <td>532702</td>
        <td>Guj.St.Petronet</td>
        <td>Miscellaneous</td>
        <td>GSPL</td>
        <td>GUJARAT STATE PETRONET LIMITED</td>
        <td>2887</td>
        <td>GSPL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1640</td>
        <td>HEG</td>
        <td>509631</td>
        <td>HEG</td>
        <td>Electrodes - Graphites</td>
        <td>HEG</td>
        <td>HEG LIMITED</td>
        <td>2888</td>
        <td>HEG</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1627</td>
        <td>HBLPOWER</td>
        <td>517271</td>
        <td>HBL Power System</td>
        <td>Auto Ancillaries</td>
        <td>HBLPOW</td>
        <td>HBL POWER SYSTEMS LIMITED</td>
        <td>2889</td>
        <td>HBLPOWER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1630</td>
        <td>HCLTECH</td>
        <td>532281</td>
        <td>HCL Technologies</td>
        <td>Computers - Software - Large</td>
        <td>HCLTEC</td>
        <td>HCL TECHNOLOGIES LIMITED</td>
        <td>2890</td>
        <td>HCLTECH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1632</td>
        <td>HDFCAMC</td>
        <td>541729</td>
        <td>HDFC AMC</td>
        <td>Finance &amp; Investments</td>
        <td>HDFAMC</td>
        <td>HDFC ASSET MANAGEMENT CO LTD</td>
        <td>2891</td>
        <td>HDFCAMC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1633</td>
        <td>HDFCBANK</td>
        <td>500180</td>
        <td>HDFC Bank</td>
        <td>Banks - Private Sector</td>
        <td>HDFBAN</td>
        <td>HDFC BANK LIMITED 1446 HDFC BANK WARRANT AUG 23</td>
        <td>2892</td>
        <td>HDFCBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1634</td>
        <td>HDFCLIFE</td>
        <td>540777</td>
        <td>HDFC Life Insur.</td>
        <td>Finance &amp; Investments</td>
        <td>HDFSTA</td>
        <td>HDFC LIFE INSURANCE COM LTD</td>
        <td>2893</td>
        <td>HDFCLIFE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1655</td>
        <td>HFCL</td>
        <td>500183</td>
        <td>HFCL</td>
        <td>Engineering - Turnkey Services</td>
        <td>HIMFUT</td>
        <td>HFCL LIMITED</td>
        <td>2894</td>
        <td>HFCL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1599</td>
        <td>HAPPSTMNDS</td>
        <td>543227</td>
        <td>Happiest Minds</td>
        <td>Computers - Software - Medium / Small</td>
        <td>HAPMIN</td>
        <td>HAPPIEST MINDS TECHNOLOGIES</td>
        <td>2895</td>
        <td>HAPPSTMNDS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1600</td>
        <td>HAPPYFORGE</td>
        <td>544057</td>
        <td>Happy Forgings</td>
        <td>Castings &amp; Forgings</td>
        <td>HAPFOR</td>
        <td>HAPPY FORGINGS LIMITED</td>
        <td>2896</td>
        <td>HAPPYFORGE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1619</td>
        <td>HAVELLS</td>
        <td>517354</td>
        <td>Havells India</td>
        <td>Electric Equipment</td>
        <td>HAVIND</td>
        <td>HAVELLS INDIA LIMITED</td>
        <td>2897</td>
        <td>HAVELLS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1651</td>
        <td>HEROMOTOCO</td>
        <td>500182</td>
        <td>Hero Motocorp</td>
        <td>Automobiles - Motorcycles / Mopeds</td>
        <td>HERHON</td>
        <td>HERO MOTOCORP LIMITED</td>
        <td>2898</td>
        <td>HEROMOTOCO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1665</td>
        <td>HSCL</td>
        <td>500184</td>
        <td>Himadri Special</td>
        <td>Chemicals</td>
        <td>HIMCHE</td>
        <td>HIMADRI SPECIALITY CHEM LTD</td>
        <td>2899</td>
        <td>HSCL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1683</td>
        <td>HINDALCO</td>
        <td>500440</td>
        <td>Hindalco Inds.</td>
        <td>Aluminium and Aluminium Products</td>
        <td>HINDAL</td>
        <td>HINDALCO INDUSTRIES LIMITED</td>
        <td>2900</td>
        <td>HINDALCO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1672</td>
        <td>HAL</td>
        <td>541154</td>
        <td>Hind.Aeronautics</td>
        <td>Engineering</td>
        <td>HINAER</td>
        <td>HINDUSTAN AERONAUTICS LIMITED</td>
        <td>2901</td>
        <td>HAL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1689</td>
        <td>HINDCOPPER</td>
        <td>513599</td>
        <td>Hindustan Copper</td>
        <td>Mining / Minerals / Metals</td>
        <td>HINCOP</td>
        <td>HINDUSTAN COPPER LIMITED</td>
        <td>2902</td>
        <td>HINDCOPPER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1590</td>
        <td>HINDPETRO</td>
        <td>500104</td>
        <td>H P C L</td>
        <td>Refineries</td>
        <td>HINPET</td>
        <td>HINDUSTAN PETROLEUM CORP</td>
        <td>2903</td>
        <td>HINDPETRO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1670</td>
        <td>HINDUNILVR</td>
        <td>500696</td>
        <td>Hind. Unilever</td>
        <td>Personal Care - Multinational</td>
        <td>HINLEV</td>
        <td>HINDUSTAN UNILEVER LIMITED</td>
        <td>2904</td>
        <td>HINDUNILVR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1694</td>
        <td>HINDZINC</td>
        <td>500188</td>
        <td>Hindustan Zinc</td>
        <td>Mining / Minerals / Metals</td>
        <td>HINZIN</td>
        <td>HINDUSTAN ZINC LTD</td>
        <td>2905</td>
        <td>HINDZINC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1700</td>
        <td>POWERINDIA</td>
        <td>543187</td>
        <td>Hitachi Energy</td>
        <td>Electric Equipment</td>
        <td>ABBPOW</td>
        <td>HITACHI ENERGY INDIA LIMITED</td>
        <td>2906</td>
        <td>POWERINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1709</td>
        <td>HOMEFIRST</td>
        <td>543259</td>
        <td>Home First Finan</td>
        <td>Finance - Housing</td>
        <td>HOMFIR</td>
        <td>HOME FIRST FINANCE COMPANY IND</td>
        <td>2907</td>
        <td>HOMEFIRST</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1711</td>
        <td>HONASA</td>
        <td>544014</td>
        <td>Honasa Consumer</td>
        <td>Trading</td>
        <td>HONCON</td>
        <td>HONASA CONSUMER LTD</td>
        <td>2908</td>
        <td>HONASA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1713</td>
        <td>HONAUT</td>
        <td>517174</td>
        <td>Honeywell Auto</td>
        <td>Electronics - Components</td>
        <td>HONAUT</td>
        <td>HONEYWELL AUTOMATION INDIA LTD</td>
        <td>2909</td>
        <td>HONAUT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1593</td>
        <td>HUDCO</td>
        <td>540530</td>
        <td>H U D C O</td>
        <td>Finance - Housing</td>
        <td>HUDCO</td>
        <td>HOUSING URBAN DEV CO LTD HUDCO</td>
        <td>2910</td>
        <td>HUDCO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1736</td>
        <td>ICICIBANK</td>
        <td>532174</td>
        <td>ICICI Bank</td>
        <td>Banks - Private Sector</td>
        <td>ICIBAN</td>
        <td>ICICI BANK LIMITED</td>
        <td>2911</td>
        <td>ICICIBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1737</td>
        <td>ICICIGI</td>
        <td>540716</td>
        <td>ICICI Lombard</td>
        <td>Finance &amp; Investments</td>
        <td>ICILOM</td>
        <td>ICICI LOMBARD GEN INSURANCE CO</td>
        <td>2912</td>
        <td>ICICIGI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1738</td>
        <td>ICICIPRULI</td>
        <td>540133</td>
        <td>ICICI Pru Life</td>
        <td>Finance &amp; Investments</td>
        <td>ICIPRU</td>
        <td>ICICI PRUDENTIAL LIFE INS CO</td>
        <td>2913</td>
        <td>ICICIPRULI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1739</td>
        <td>ISEC</td>
        <td>541179</td>
        <td>ICICI Securities</td>
        <td>Finance &amp; Investments</td>
        <td>ICISEC</td>
        <td>ICICI SECURITIES LTD ISEC</td>
        <td>2914</td>
        <td>ISEC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1741</td>
        <td>IDBI</td>
        <td>500116</td>
        <td>IDBI Bank</td>
        <td>Banks - Private Sector</td>
        <td>IDBI</td>
        <td>IDBI BANK LIMITED</td>
        <td>2915</td>
        <td>IDBI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1744</td>
        <td>IDFCFIRSTB</td>
        <td>539437</td>
        <td>IDFC First Bank</td>
        <td>Banks - Private Sector</td>
        <td>IDFBAN</td>
        <td>IDFC FIRST BANK LIMITED</td>
        <td>2916</td>
        <td>IDFCFIRSTB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1724</td>
        <td>IDFC</td>
        <td>532659</td>
        <td>I D F C</td>
        <td>Finance &amp; Investments</td>
        <td>IDFC</td>
        <td>IDFC LIMITED</td>
        <td>2917</td>
        <td>IDFC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1755</td>
        <td>IIFL</td>
        <td>532636</td>
        <td>IIFL Finance</td>
        <td>Finance &amp; Investments</td>
        <td>IIFHOL</td>
        <td>IIFL FINANCE LIMITED 3667 8.25% IIFL Finance Ltd. Oct 23 3668 0% IIFL Finance Ltd. Oct 23</td>
        <td>2918</td>
        <td>IIFL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1909</td>
        <td>IRB</td>
        <td>532947</td>
        <td>IRB Infra.Devl.</td>
        <td>Construction</td>
        <td>IRBINF</td>
        <td>IRB INFRASTRUCTURE DEVELOPERS</td>
        <td>2919</td>
        <td>IRB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1911</td>
        <td>IRCON</td>
        <td>541956</td>
        <td>Ircon Intl.</td>
        <td>Construction</td>
        <td>IRCINT</td>
        <td>IRCON INTERNATIONAL LIMITED</td>
        <td>2920</td>
        <td>IRCON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1926</td>
        <td>ITC</td>
        <td>500875</td>
        <td>ITC</td>
        <td>Cigarettes</td>
        <td>ITC</td>
        <td>ITC LIMITED</td>
        <td>2921</td>
        <td>ITC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1929</td>
        <td>ITI</td>
        <td>523610</td>
        <td>ITI</td>
        <td>Telecommunications - Equipment</td>
        <td>ITI</td>
        <td>ITI LIMITED INDIAN TELEPHIND</td>
        <td>2922</td>
        <td>ITI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1780</td>
        <td>INDIACEM</td>
        <td>530005</td>
        <td>India Cements</td>
        <td>Cement - South India</td>
        <td>INDCEM</td>
        <td>INDIA CEMENTS LTD</td>
        <td>2923</td>
        <td>INDIACEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1795</td>
        <td>INDIAMART</td>
        <td>542726</td>
        <td>Indiamart Inter.</td>
        <td>Miscellaneous</td>
        <td>INDMAR</td>
        <td>INDIAMART INTERMESH LIMITED</td>
        <td>2925</td>
        <td>INDIAMART</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1798</td>
        <td>INDIANB</td>
        <td>532814</td>
        <td>Indian Bank</td>
        <td>Banks - Public Sector</td>
        <td>INDIBA</td>
        <td>INDIAN BANK</td>
        <td>2926</td>
        <td>INDIANB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1801</td>
        <td>IEX</td>
        <td>540750</td>
        <td>Indian Energy Ex</td>
        <td>Miscellaneous</td>
        <td>INDEN</td>
        <td>INDIAN ENERGY EXCHANGE LIMITED</td>
        <td>2927</td>
        <td>IEX</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1802</td>
        <td>INDHOTEL</td>
        <td>500850</td>
        <td>Indian Hotels Co</td>
        <td>Hotels</td>
        <td>INDHOT</td>
        <td>INDIAN HOTELS CO LTD</td>
        <td>2928</td>
        <td>INDHOTEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1727</td>
        <td>IOC</td>
        <td>530965</td>
        <td>I O C L</td>
        <td>Refineries</td>
        <td>INDOIL</td>
        <td>INDIAN OIL CORPORATION LIMITED</td>
        <td>2929</td>
        <td>IOC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1726</td>
        <td>IOB</td>
        <td>532388</td>
        <td>I O B</td>
        <td>Banks - Public Sector</td>
        <td>INDOVE</td>
        <td>INDIAN OVERSEAS BANK</td>
        <td>2930</td>
        <td>IOB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1729</td>
        <td>IRCTC</td>
        <td>542830</td>
        <td>I R C T C</td>
        <td>Travel Agencies</td>
        <td>INDRAI</td>
        <td>INDIAN RAIL CAT AND TOUR IRCTC</td>
        <td>2931</td>
        <td>IRCTC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1730</td>
        <td>IRFC</td>
        <td>543257</td>
        <td>I R F C</td>
        <td>Finance - Term-Lending Institutions</td>
        <td>INDR</td>
        <td>INDIAN RAILWAY FIN CORP LTD</td>
        <td>2932</td>
        <td>IRFC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1815</td>
        <td>INDIGOPNTS</td>
        <td>543258</td>
        <td>Indigo Paints</td>
        <td>Paints / Varnishes</td>
        <td>INDPAI</td>
        <td>INDIGO PAINTS LIMITED</td>
        <td>2933</td>
        <td>INDIGOPNTS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1838</td>
        <td>IGL</td>
        <td>532514</td>
        <td>Indraprastha Gas</td>
        <td>Miscellaneous</td>
        <td>INDGAS</td>
        <td>INDRAPRASHTHA GAS LTD</td>
        <td>2934</td>
        <td>IGL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1843</td>
        <td>INDUSTOWER</td>
        <td>534816</td>
        <td>Indus Towers</td>
        <td>Transmisson Line Towers / Equipment</td>
        <td>BHAINF</td>
        <td>INDUS TOWERS LIMITED</td>
        <td>2935</td>
        <td>INDUSTOWER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1844</td>
        <td>INDUSINDBK</td>
        <td>532187</td>
        <td>IndusInd Bank</td>
        <td>Banks - Private Sector</td>
        <td>INDBA</td>
        <td>INDUSIND BANK LIMITED</td>
        <td>2936</td>
        <td>INDUSINDBK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1849</td>
        <td>NAUKRI</td>
        <td>532777</td>
        <td>Info Edg.(India)</td>
        <td>Miscellaneous</td>
        <td>INFEDG</td>
        <td>INFO EDGE (INDIA) LIMITED</td>
        <td>2937</td>
        <td>NAUKRI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1854</td>
        <td>INFY</td>
        <td>500209</td>
        <td>Infosys</td>
        <td>Computers - Software - Large</td>
        <td>INFTEC</td>
        <td>INFOSYS LTD</td>
        <td>2938</td>
        <td>INFY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1870</td>
        <td>INOXWIND</td>
        <td>539083</td>
        <td>Inox Wind</td>
        <td>Electric Equipment</td>
        <td>INOWIN</td>
        <td>INOX WIND LIMITED</td>
        <td>2939</td>
        <td>INOXWIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1887</td>
        <td>INTELLECT</td>
        <td>538835</td>
        <td>Intellect Design</td>
        <td>Computers - Software - Medium / Small</td>
        <td>INTDES</td>
        <td>INTELLECT DESIGN ARENA LIMITED</td>
        <td>2940</td>
        <td>INTELLECT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1894</td>
        <td>INDIGO</td>
        <td>539448</td>
        <td>Interglobe Aviat</td>
        <td>Transport - Airlines</td>
        <td>INTAVI</td>
        <td>INTERGLOBE AVIATION LIMITED</td>
        <td>2941</td>
        <td>INDIGO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1908</td>
        <td>IPCALAB</td>
        <td>524494</td>
        <td>Ipca Labs.</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>IPCLAB</td>
        <td>IPCA LABORATORIES LTD</td>
        <td>2942</td>
        <td>IPCALAB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1936</td>
        <td>JBCHEPHARM</td>
        <td>506943</td>
        <td>J B Chemicals &amp;</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>JBCHEM</td>
        <td>JB CHEMICALS &amp; PHARMACEUTICA</td>
        <td>2943</td>
        <td>JBCHEPHARM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1938</td>
        <td>JKCEMENT</td>
        <td>532644</td>
        <td>J K Cements</td>
        <td>Cement - North India</td>
        <td>JKCEME</td>
        <td>JK CEMENT LIMITED</td>
        <td>2944</td>
        <td>JKCEMENT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1986</td>
        <td>JBMA</td>
        <td>532605</td>
        <td>JBM Auto</td>
        <td>Auto Ancillaries</td>
        <td>JBMAUT</td>
        <td>JBM AUTO LIMITED</td>
        <td>2945</td>
        <td>JBMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2019</td>
        <td>JKLAKSHMI</td>
        <td>500380</td>
        <td>JK Lakshmi Cem.</td>
        <td>Cement - North India</td>
        <td>JKLAKS</td>
        <td>JK LAKSHMI CEMENT LIMITED</td>
        <td>2946</td>
        <td>JKLAKSHMI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2020</td>
        <td>JKPAPER</td>
        <td>532162</td>
        <td>JK Paper</td>
        <td>Paper</td>
        <td>JKPAP</td>
        <td>JK PAPER LIMITED</td>
        <td>2947</td>
        <td>JKPAPER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2023</td>
        <td>JMFINANCIL</td>
        <td>523405</td>
        <td>JM Financial</td>
        <td>Finance &amp; Investments</td>
        <td>JMFINA</td>
        <td>JM FINANCIAL LIMITED</td>
        <td>2948</td>
        <td>JMFINANCIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2040</td>
        <td>JSWENERGY</td>
        <td>533148</td>
        <td>JSW Energy</td>
        <td>Power Generation And Supply</td>
        <td>JSWENE</td>
        <td>JSW ENERGY LIMITED</td>
        <td>2949</td>
        <td>JSWENERGY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2042</td>
        <td>JSWINFRA</td>
        <td>543994</td>
        <td>JSW Infrast</td>
        <td>Miscellaneous</td>
        <td>JSWINF</td>
        <td>JSW INFRASTRUCTURE LIMITED</td>
        <td>2950</td>
        <td>JSWINFRA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2043</td>
        <td>JSWSTEEL</td>
        <td>500228</td>
        <td>JSW Steel</td>
        <td>Steel - Large</td>
        <td>JSWSTE</td>
        <td>JSW STEEL LIMITED</td>
        <td>2951</td>
        <td>JSWSTEEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1949</td>
        <td>JAIBALAJI</td>
        <td>532976</td>
        <td>Jai Balaji Inds.</td>
        <td>Steel - Large</td>
        <td>JAIBAL</td>
        <td>JAI BALAJI INDUSTRIES LIMITED</td>
        <td>2952</td>
        <td>JAIBALAJI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1934</td>
        <td>J&amp;KBANK</td>
        <td>532209</td>
        <td>J &amp; K Bank</td>
        <td>Banks - Private Sector</td>
        <td>JAMKAS</td>
        <td>JAMMU AND KASHMIR BANK LTD</td>
        <td>2953</td>
        <td>J&amp;KBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2011</td>
        <td>JINDALSAW</td>
        <td>500378</td>
        <td>Jindal Saw</td>
        <td>Steel - Large</td>
        <td>JINSAW</td>
        <td>JINDAL SAW LIMITED</td>
        <td>2954</td>
        <td>JINDALSAW</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2012</td>
        <td>JSL</td>
        <td>532508</td>
        <td>Jindal Stain.</td>
        <td>Steel - Large</td>
        <td>JINSTA</td>
        <td>JINDAL STAINLESS LIMITED</td>
        <td>2955</td>
        <td>JSL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2013</td>
        <td>JINDALSTEL</td>
        <td>532286</td>
        <td>Jindal Steel</td>
        <td>Steel - Sponge Iron</td>
        <td>JINSP</td>
        <td>JINDAL STEEL &amp; POWER LIMITED</td>
        <td>2956</td>
        <td>JINDALSTEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2015</td>
        <td>JIOFIN</td>
        <td>543940</td>
        <td>Jio Financial</td>
        <td>Finance &amp; Investments</td>
        <td>JIOFIN</td>
        <td>JIO FINANCIAL SERVICES LIMITED</td>
        <td>2957</td>
        <td>JIOFIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2046</td>
        <td>JUBLFOOD</td>
        <td>533155</td>
        <td>Jubilant Food.</td>
        <td>Hotels</td>
        <td>JUBFOO</td>
        <td>JUBILANT FOODWORKS LIMITED</td>
        <td>2958</td>
        <td>JUBLFOOD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2048</td>
        <td>JUBLINGREA</td>
        <td>543271</td>
        <td>Jubilant Ingrev.</td>
        <td>Chemicals</td>
        <td>JUBING</td>
        <td>JUBILANT INGREVIA LIMITED</td>
        <td>2959</td>
        <td>JUBLINGREA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2049</td>
        <td>JUBLPHARMA</td>
        <td>530019</td>
        <td>Jubilant Pharmo</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs</td>
        <td>JUBLIF</td>
        <td>JUBILANT PHARMOVA LIMITED</td>
        <td>2960</td>
        <td>JUBLPHARMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2056</td>
        <td>JWL</td>
        <td>533272</td>
        <td>Jupiter Wagons</td>
        <td>Engineering</td>
        <td>COMENG</td>
        <td>JUPITER WAGONS LIMITED</td>
        <td>2961</td>
        <td>JWL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2057</td>
        <td>JUSTDIAL</td>
        <td>535648</td>
        <td>Just Dial</td>
        <td>Miscellaneous</td>
        <td>JUSDIA</td>
        <td>JUST DIAL LIMITED</td>
        <td>2962</td>
        <td>JUSTDIAL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2059</td>
        <td>JYOTHYLAB</td>
        <td>532926</td>
        <td>Jyothy Labs</td>
        <td>Personal Care - Indian</td>
        <td>JYOLAB</td>
        <td>JYOTHY LABS LIMITED</td>
        <td>2963</td>
        <td>JYOTHYLAB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2068</td>
        <td>KPRMILL</td>
        <td>532889</td>
        <td>K P R Mill Ltd</td>
        <td>Textiles - Products</td>
        <td>KPRMIL</td>
        <td>KPR MILL LTD</td>
        <td>2964</td>
        <td>KPRMILL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2145</td>
        <td>KEI</td>
        <td>517569</td>
        <td>KEI Industries</td>
        <td>Cables - Power</td>
        <td>KEIIND</td>
        <td>KEI INDUSTRIES LIMITED</td>
        <td>2965</td>
        <td>KEI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2213</td>
        <td>KNRCON</td>
        <td>532942</td>
        <td>KNR Construct.</td>
        <td>Construction</td>
        <td>KNRCON</td>
        <td>KNR CONSTRUCTIONS LIMITED</td>
        <td>2966</td>
        <td>KNRCON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2240</td>
        <td>KPITTECH</td>
        <td>542651</td>
        <td>KPIT Technologi.</td>
        <td>Computers - Software - Medium / Small</td>
        <td>KPITE</td>
        <td>KPIT TECHNOLOGIES LIMITED</td>
        <td>2967</td>
        <td>KPITTECH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2243</td>
        <td>KRBL</td>
        <td>530813</td>
        <td>KRBL</td>
        <td>Food - Processing - Indian</td>
        <td>KRBL</td>
        <td>KRBL LIMITED</td>
        <td>2968</td>
        <td>KRBL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2265</td>
        <td>KSB</td>
        <td>500249</td>
        <td>KSB</td>
        <td>Pumps</td>
        <td>KSBPUM</td>
        <td>KSB LIMITED</td>
        <td>2969</td>
        <td>KSB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2083</td>
        <td>KAJARIACER</td>
        <td>500233</td>
        <td>Kajaria Ceramics</td>
        <td>Ceramics - Tiles / Sanitaryware</td>
        <td>KAJCER</td>
        <td>KAJARIA CERAMICS LTD</td>
        <td>2970</td>
        <td>KAJARIACER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2090</td>
        <td>KPIL</td>
        <td>522287</td>
        <td>Kalpataru Proj.</td>
        <td>Transmisson Line Towers / Equipment</td>
        <td>KALPOW</td>
        <td>KALPATARU PROJECTS INTL. LTD</td>
        <td>2971</td>
        <td>KPIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2092</td>
        <td>KALYANKJIL</td>
        <td>543278</td>
        <td>Kalyan Jewellers</td>
        <td>Diamond Cutting / Jewellery</td>
        <td>KALJEW</td>
        <td>KALYAN JEWELLERS INDIA LIMITED</td>
        <td>2972</td>
        <td>KALYANKJIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2113</td>
        <td>KANSAINER</td>
        <td>500165</td>
        <td>Kansai Nerolac</td>
        <td>Paints / Varnishes</td>
        <td>KANNER</td>
        <td>KANSAI NEROLAC PAINTS</td>
        <td>2973</td>
        <td>KANSAINER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2124</td>
        <td>KARURVYSYA</td>
        <td>590003</td>
        <td>Karur Vysya Bank</td>
        <td>Banks - Private Sector</td>
        <td>KARVYS</td>
        <td>KARUR VYSYA BANK LTD</td>
        <td>2974</td>
        <td>KARURVYSYA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2136</td>
        <td>KAYNES</td>
        <td>543664</td>
        <td>Kaynes Tech</td>
        <td>Electronics - Components</td>
        <td>KAYTEC</td>
        <td>KAYNES TECHNOLOGY IND LIMITED</td>
        <td>2975</td>
        <td>KAYNES</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2066</td>
        <td>KEC</td>
        <td>532714</td>
        <td>K E C Intl.</td>
        <td>Transmisson Line Towers / Equipment</td>
        <td>KECIN</td>
        <td>KEC INTERNATIONAL LTD (FORMER</td>
        <td>2976</td>
        <td>KEC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2164</td>
        <td>KFINTECH</td>
        <td>543720</td>
        <td>KFin Technolog.</td>
        <td>Miscellaneous</td>
        <td>KFITEC</td>
        <td>KFIN TECHNOLOGIES LIMITED</td>
        <td>2977</td>
        <td>KFINTECH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2227</td>
        <td>KOTAKBANK</td>
        <td>500247</td>
        <td>Kotak Mah. Bank</td>
        <td>Banks - Private Sector</td>
        <td>KOTMAH</td>
        <td>KOTAK MAHINDRA BANK LTD</td>
        <td>2978</td>
        <td>KOTAKBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2255</td>
        <td>KIMS</td>
        <td>543308</td>
        <td>Krishna Institu.</td>
        <td>Healthcare</td>
        <td>KRIINS</td>
        <td>KRISHNA INSTITUTE OF MED SCI</td>
        <td>2979</td>
        <td>KIMS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2280</td>
        <td>LTF</td>
        <td>533519</td>
        <td>L&amp;T Finance Ltd</td>
        <td>Finance &amp; Investments</td>
        <td>LTFINA</td>
        <td>L&amp;T FINANCE LIMITED</td>
        <td>2980</td>
        <td>LTF</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2281</td>
        <td>LTTS</td>
        <td>540115</td>
        <td>L&amp;T Technology</td>
        <td>Computers - Software - Large</td>
        <td>LTTEC</td>
        <td>L&amp;T TECHNOLOGIES LIMITED</td>
        <td>2981</td>
        <td>LTTS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2334</td>
        <td>LICHSGFIN</td>
        <td>500253</td>
        <td>LIC Housing Fin.</td>
        <td>Finance - Housing</td>
        <td>LICHF</td>
        <td>LIC HOUSING FINANCE LIMITED</td>
        <td>2982</td>
        <td>LICHSGFIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2365</td>
        <td>LTIM</td>
        <td>540005</td>
        <td>LTIMindtree</td>
        <td>Computers - Software - Large</td>
        <td>LTINFO</td>
        <td>LTIMINDTREE LIMITED</td>
        <td>2983</td>
        <td>LTIM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2304</td>
        <td>LT</td>
        <td>500510</td>
        <td>Larsen &amp; Toubro</td>
        <td>Engineering - Turnkey Services</td>
        <td>LARTOU</td>
        <td>LARSEN AND TOUBRO LIMITED</td>
        <td>2984</td>
        <td>LT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2307</td>
        <td>LATENTVIEW</td>
        <td>543398</td>
        <td>Latent View</td>
        <td>Computers - Software - Medium / Small</td>
        <td>LATVIE</td>
        <td>LATENT VIEW ANALYTICS LIMITED</td>
        <td>2985</td>
        <td>LATENTVIEW</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2309</td>
        <td>LAURUSLABS</td>
        <td>540222</td>
        <td>Laurus Labs</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>LAULAB</td>
        <td>LAURUS LABS LIMITED</td>
        <td>2986</td>
        <td>LAURUSLABS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2312</td>
        <td>LXCHEM</td>
        <td>543277</td>
        <td>Laxmi Organic</td>
        <td>Chemicals</td>
        <td>LAXORG</td>
        <td>LAXMI ORGANIC INDUSTRIES LTD</td>
        <td>2987</td>
        <td>LXCHEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2323</td>
        <td>LEMONTREE</td>
        <td>541233</td>
        <td>Lemon Tree Hotel</td>
        <td>Hotels</td>
        <td>LEMTRE</td>
        <td>LEMON TREE HOTELS LIMITED</td>
        <td>2988</td>
        <td>LEMONTREE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2335</td>
        <td>LICI</td>
        <td>543526</td>
        <td>Life Insurance</td>
        <td>Finance &amp; Investments</td>
        <td>LIC</td>
        <td>LIFE INSURANCE CORP OF IND LIC</td>
        <td>2989</td>
        <td>LICI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2342</td>
        <td>LINDEINDIA</td>
        <td>523457</td>
        <td>Linde India</td>
        <td>Chemicals</td>
        <td>LININ</td>
        <td>LINDE INDIA LIMITED</td>
        <td>2990</td>
        <td>LINDEINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2350</td>
        <td>LLOYDSME</td>
        <td>512455</td>
        <td>Lloyds Metals</td>
        <td>Mining / Minerals / Metals</td>
        <td>LLOMET</td>
        <td>LLOYDS METALS AND ENERGY LIMIT</td>
        <td>2991</td>
        <td>LLOYDSME</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2371</td>
        <td>LUPIN</td>
        <td>500257</td>
        <td>Lupin</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>LUPIN</td>
        <td>LUPIN LIMITED</td>
        <td>2992</td>
        <td>LUPIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2614</td>
        <td>MMTC</td>
        <td>513377</td>
        <td>MMTC</td>
        <td>Trading</td>
        <td>MINERA</td>
        <td>MMTC LIMITED</td>
        <td>2993</td>
        <td>MMTC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2665</td>
        <td>MRF</td>
        <td>500290</td>
        <td>MRF</td>
        <td>Tyres</td>
        <td>MRFTYR</td>
        <td>MRF LTD</td>
        <td>2994</td>
        <td>MRF</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2673</td>
        <td>MTARTECH</td>
        <td>543270</td>
        <td>MTAR Technologie</td>
        <td>Engineering</td>
        <td>MTATEC</td>
        <td>MTAR TECHNOLOGIES LIMITED</td>
        <td>2995</td>
        <td>MTARTECH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2401</td>
        <td>LODHA</td>
        <td>543287</td>
        <td>Macrotech Devel.</td>
        <td>Construction</td>
        <td>MACDEV</td>
        <td>MACROTECH DEVELOPERS LIMITED</td>
        <td>2996</td>
        <td>LODHA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2432</td>
        <td>MGL</td>
        <td>539957</td>
        <td>Mahanagar Gas</td>
        <td>Miscellaneous</td>
        <td>MAHGAS</td>
        <td>MAHANAGAR GAS LIMITED</td>
        <td>2997</td>
        <td>MGL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2424</td>
        <td>MAHSEAMLES</td>
        <td>500265</td>
        <td>Mah. Seamless</td>
        <td>Steel - Medium / Small</td>
        <td>MAHSEA</td>
        <td>MAHARASHTRA SEAMLESS LTD</td>
        <td>2998</td>
        <td>MAHSEAMLES</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2380</td>
        <td>M&amp;MFIN</td>
        <td>532720</td>
        <td>M &amp; M Fin. Serv.</td>
        <td>Finance &amp; Investments</td>
        <td>MAHFIN</td>
        <td>MAHINDRA &amp; MAHINDRA FINANCIAL</td>
        <td>2999</td>
        <td>M&amp;MFIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2379</td>
        <td>M&amp;M</td>
        <td>500520</td>
        <td>M &amp; M</td>
        <td>Automobiles - Passenger Cars</td>
        <td>MAHMAH</td>
        <td>MAHINDRA &amp; MAHINDRA LIMITED</td>
        <td>3000</td>
        <td>M&amp;M</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2439</td>
        <td>MHRIL</td>
        <td>533088</td>
        <td>Mahindra Holiday</td>
        <td>Hotels</td>
        <td>MAHHOL</td>
        <td>MAHINDRA HOLIDAYS &amp; RESORTS IN</td>
        <td>3001</td>
        <td>MHRIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2440</td>
        <td>MAHLIFE</td>
        <td>532313</td>
        <td>Mahindra Life.</td>
        <td>Construction</td>
        <td>MAHLIF</td>
        <td>MAHINDRA LIFESPACE DEVELOPERS</td>
        <td>3002</td>
        <td>MAHLIFE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2458</td>
        <td>MANAPPURAM</td>
        <td>531213</td>
        <td>Manappuram Fin.</td>
        <td>Finance &amp; Investments</td>
        <td>MANAFI</td>
        <td>MANAPPURAM FINANCE LIMITED</td>
        <td>3003</td>
        <td>MANAPPURAM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2388</td>
        <td>MRPL</td>
        <td>500109</td>
        <td>M R P L</td>
        <td>Refineries</td>
        <td>MRPL</td>
        <td>MANGALORE REFINERY &amp; PETROCHEM</td>
        <td>3004</td>
        <td>MRPL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2476</td>
        <td>MANKIND</td>
        <td>543904</td>
        <td>Mankind Pharma</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>MAPHA</td>
        <td>MANKIND PHARMA LIMITED</td>
        <td>3005</td>
        <td>MANKIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2492</td>
        <td>MARICO</td>
        <td>531642</td>
        <td>Marico</td>
        <td>Solvent Extraction</td>
        <td>MARLIM</td>
        <td>MARICO LIMITED</td>
        <td>3006</td>
        <td>MARICO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2506</td>
        <td>MARUTI</td>
        <td>532500</td>
        <td>Maruti Suzuki</td>
        <td>Automobiles - Passenger Cars</td>
        <td>MARUTI</td>
        <td>MARUTI SUZUKI INDIA LTD</td>
        <td>3007</td>
        <td>MARUTI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2511</td>
        <td>MASTEK</td>
        <td>523704</td>
        <td>Mastek</td>
        <td>Computers - Software - Medium / Small</td>
        <td>MASTEK</td>
        <td>MASTEK LIMITED</td>
        <td>3008</td>
        <td>MASTEK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2519</td>
        <td>MFSL</td>
        <td>500271</td>
        <td>Max Financial</td>
        <td>Finance &amp; Investments</td>
        <td>MAXFIN</td>
        <td>MAX FINANCIAL SERVICES LIMITED</td>
        <td>3009</td>
        <td>MFSL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2520</td>
        <td>MAXHEALTH</td>
        <td>543220</td>
        <td>Max Healthcare</td>
        <td>Healthcare</td>
        <td>MAXHEA</td>
        <td>MAX HEALTHCARE INSTITUTE LTD</td>
        <td>3010</td>
        <td>MAXHEALTH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2529</td>
        <td>MAZDOCK</td>
        <td>543237</td>
        <td>Mazagon Dock</td>
        <td>Miscellaneous</td>
        <td>MAZDOC</td>
        <td>MAZAGON DOCK SHIPBUILDERS LTD</td>
        <td>3011</td>
        <td>MAZDOCK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2544</td>
        <td>MEDPLUS</td>
        <td>543427</td>
        <td>Medplus Health</td>
        <td>Trading</td>
        <td>MEDHEA</td>
        <td>MEDPLUS HEALTH SERVICES</td>
        <td>3012</td>
        <td>MEDPLUS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2572</td>
        <td>METROBRAND</td>
        <td>543426</td>
        <td>Metro Brands</td>
        <td>Leather / Leather Products</td>
        <td>METBRA</td>
        <td>METRO BRANDS LIMITED</td>
        <td>3013</td>
        <td>METROBRAND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2574</td>
        <td>METROPOLIS</td>
        <td>542650</td>
        <td>Metropolis Healt</td>
        <td>Healthcare</td>
        <td>METHEA</td>
        <td>METROPOLIS HEALTHCARE LIMITED</td>
        <td>3014</td>
        <td>METROPOLIS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2592</td>
        <td>MINDACORP</td>
        <td>538962</td>
        <td>Minda Corp</td>
        <td>Auto Ancillaries</td>
        <td>MINCOR</td>
        <td>MINDA CORPORATION LTD</td>
        <td>3015</td>
        <td>MINDACORP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2651</td>
        <td>MSUMI</td>
        <td>543498</td>
        <td>Motherson Wiring</td>
        <td>Auto Ancillaries</td>
        <td>MOTSU</td>
        <td>MOTHERSON SUMI WIRING IND LTD</td>
        <td>3016</td>
        <td>MSUMI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2652</td>
        <td>MOTILALOFS</td>
        <td>532892</td>
        <td>Motil.Oswal.Fin.</td>
        <td>Finance &amp; Investments</td>
        <td>MOTOSW</td>
        <td>MOTILAL OSWAL FINANCIAL SERVIC</td>
        <td>3017</td>
        <td>MOTILALOFS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2659</td>
        <td>MPHASIS</td>
        <td>526299</td>
        <td>Mphasis</td>
        <td>Computers - Software - Large</td>
        <td>MPHLIM</td>
        <td>MPHASIS LIMITED</td>
        <td>3018</td>
        <td>MPHASIS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2683</td>
        <td>MCX</td>
        <td>534091</td>
        <td>Multi Comm. Exc.</td>
        <td>Miscellaneous</td>
        <td>MCX</td>
        <td>MULTI COMMODITY EXCHANGE</td>
        <td>3019</td>
        <td>MCX</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2695</td>
        <td>MUTHOOTFIN</td>
        <td>533398</td>
        <td>Muthoot Finance</td>
        <td>Finance &amp; Investments</td>
        <td>MUTFIN</td>
        <td>MUTHOOT FINANCE LIMITED</td>
        <td>3020</td>
        <td>MUTHOOTFIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2735</td>
        <td>NATCOPHARM</td>
        <td>524816</td>
        <td>Natco Pharma</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>NATPHA</td>
        <td>NATCO PHARMA LIMITED</td>
        <td>3021</td>
        <td>NATCOPHARM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2765</td>
        <td>NBCC</td>
        <td>534309</td>
        <td>NBCC</td>
        <td>Miscellaneous</td>
        <td>NBCC</td>
        <td>NBCC (INDIA) LIMITED</td>
        <td>3022</td>
        <td>NBCC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2767</td>
        <td>NCC</td>
        <td>500294</td>
        <td>NCC</td>
        <td>Construction</td>
        <td>NAGCON</td>
        <td>NCC LIMITED</td>
        <td>3023</td>
        <td>NCC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2809</td>
        <td>NHPC</td>
        <td>533098</td>
        <td>NHPC Ltd</td>
        <td>Power Generation And Supply</td>
        <td>NHPC</td>
        <td>NHPC LIMITED</td>
        <td>3024</td>
        <td>NHPC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2841</td>
        <td>NLCINDIA</td>
        <td>513683</td>
        <td>NLC India</td>
        <td>Power Generation And Supply</td>
        <td>NEYLIG</td>
        <td>NLC INDIA LIMITED</td>
        <td>3025</td>
        <td>NLCINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2842</td>
        <td>NMDC</td>
        <td>526371</td>
        <td>NMDC</td>
        <td>Mining / Minerals / Metals</td>
        <td>NATMIN</td>
        <td>NMDC LIMITED</td>
        <td>3026</td>
        <td>NMDC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2843</td>
        <td>NSLNISP</td>
        <td>543768</td>
        <td>NMDC Steel</td>
        <td>Steel - Medium / Small</td>
        <td>NMDSTE</td>
        <td>NMDC STEEL LIMITED</td>
        <td>3027</td>
        <td>NSLNISP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2862</td>
        <td>NTPC</td>
        <td>532555</td>
        <td>NTPC</td>
        <td>Power Generation And Supply</td>
        <td>NTPC</td>
        <td>NTPC LIMITED</td>
        <td>3028</td>
        <td>NTPC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2729</td>
        <td>NH</td>
        <td>539551</td>
        <td>Narayana Hrudaya</td>
        <td>Healthcare</td>
        <td>NARHRU</td>
        <td>NARAYANA HRUDAYALAYA LIMITED</td>
        <td>3029</td>
        <td>NH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2743</td>
        <td>NATIONALUM</td>
        <td>532234</td>
        <td>Natl. Aluminium</td>
        <td>Aluminium and Aluminium Products</td>
        <td>NATALU</td>
        <td>NATIONAL ALUMINIUM CO LTD</td>
        <td>3030</td>
        <td>NATIONALUM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2758</td>
        <td>NAVINFLUOR</td>
        <td>532504</td>
        <td>Navin Fluo.Intl.</td>
        <td>Chemicals</td>
        <td>NAVFLU</td>
        <td>NAVIN FLUORINE INTERNATIONAL L</td>
        <td>3031</td>
        <td>NAVINFLUOR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2789</td>
        <td>NESTLEIND</td>
        <td>500790</td>
        <td>Nestle India</td>
        <td>Food - Processing - MNC</td>
        <td>NESIND</td>
        <td>NESTLE INDIA LIMITED</td>
        <td>3032</td>
        <td>NESTLEIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2795</td>
        <td>NETWORK18</td>
        <td>532798</td>
        <td>Netwrk.18 Media</td>
        <td>Entertainment / Electronic Media Software</td>
        <td>NETW18</td>
        <td>NETWORK 18 MEDIA &amp; INVESTMENTS</td>
        <td>3033</td>
        <td>NETWORK18</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2827</td>
        <td>NAM-INDIA</td>
        <td>540767</td>
        <td>Nippon Life Ind.</td>
        <td>Finance &amp; Investments</td>
        <td>RELNIP</td>
        <td>NIPPON LIFE IND ASSET MANAGEME</td>
        <td>3034</td>
        <td>NAM-INDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2868</td>
        <td>NUVAMA</td>
        <td>543988</td>
        <td>Nuvama Wealth</td>
        <td>Finance &amp; Investments</td>
        <td>NUVWEA</td>
        <td>NUVAMA WEALTH MANAGEMENT</td>
        <td>3035</td>
        <td>NUVAMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2869</td>
        <td>NUVOCO</td>
        <td>543334</td>
        <td>Nuvoco Vistas</td>
        <td>Cement - North India</td>
        <td>NUVVIS</td>
        <td>NUVOCO VISTAS CORPORATION LTD</td>
        <td>3036</td>
        <td>NUVOCO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2873</td>
        <td>OBEROIRLTY</td>
        <td>533273</td>
        <td>Oberoi Realty</td>
        <td>Construction</td>
        <td>OBEREA</td>
        <td>OBEROI REALTY LIMITED</td>
        <td>3037</td>
        <td>OBEROIRLTY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2871</td>
        <td>ONGC</td>
        <td>500312</td>
        <td>O N G C</td>
        <td>Oil Drilling / Allied Services</td>
        <td>ONGC</td>
        <td>OIL AND NATURAL GAS CORPORATIO</td>
        <td>3038</td>
        <td>ONGC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2882</td>
        <td>OIL</td>
        <td>533106</td>
        <td>Oil India</td>
        <td>Oil Drilling / Allied Services</td>
        <td>OILIND</td>
        <td>OIL INDIA LIMITED</td>
        <td>3039</td>
        <td>OIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2886</td>
        <td>OLECTRA</td>
        <td>532439</td>
        <td>Olectra Greentec</td>
        <td>Automobiles - LCVs / HCVs</td>
        <td>GOLTEL</td>
        <td>OLECTRA GREENTECH LIMITED</td>
        <td>3040</td>
        <td>OLECTRA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2901</td>
        <td>PAYTM</td>
        <td>543396</td>
        <td>One 97</td>
        <td>Miscellaneous</td>
        <td>ONE97</td>
        <td>ONE 97 COMMUNICATIONS PAYTM</td>
        <td>3041</td>
        <td>PAYTM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2912</td>
        <td>OFSS</td>
        <td>532466</td>
        <td>Oracle Fin.Serv.</td>
        <td>Computers - Software - Medium / Small</td>
        <td>ORAFIN</td>
        <td>ORACLE FINANCIAL SERVICES SOFT</td>
        <td>3042</td>
        <td>OFSS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3033</td>
        <td>POLICYBZR</td>
        <td>543390</td>
        <td>PB Fintech.</td>
        <td>Computers - Software - Medium / Small</td>
        <td>PBFINT</td>
        <td>PB FINTECH LTD POLICYBZR</td>
        <td>3043</td>
        <td>POLICYBZR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3036</td>
        <td>PCBL</td>
        <td>506590</td>
        <td>PCBL Ltd</td>
        <td>Chemicals</td>
        <td>PHICAR</td>
        <td>PCBL LIMITED</td>
        <td>3044</td>
        <td>PCBL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2955</td>
        <td>PIIND</td>
        <td>523642</td>
        <td>P I Industries</td>
        <td>Pesticides / Agrochemicals - Indian</td>
        <td>PIIND</td>
        <td>P I INDUSTRIES LTD</td>
        <td>3045</td>
        <td>PIIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3098</td>
        <td>PNBHOUSING</td>
        <td>540173</td>
        <td>PNB Housing</td>
        <td>Finance - Housing</td>
        <td>PNBHOU</td>
        <td>PNB HOUSING FINANCE LIMITED</td>
        <td>3046</td>
        <td>PNBHOUSING</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3099</td>
        <td>PNCINFRA</td>
        <td>539150</td>
        <td>PNC Infratech</td>
        <td>Construction</td>
        <td>PNCINF</td>
        <td>PNC INFRATECH</td>
        <td>3047</td>
        <td>PNCINFRA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3232</td>
        <td>PVRINOX</td>
        <td>532689</td>
        <td>PVR Inox</td>
        <td>Entertainment / Electronic Media Software</td>
        <td>PVRLIM</td>
        <td>PVR INOX LIMITED</td>
        <td>3048</td>
        <td>PVRINOX</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2969</td>
        <td>PAGEIND</td>
        <td>532827</td>
        <td>Page Industries</td>
        <td>Textiles - Products</td>
        <td>PAGIND</td>
        <td>PAGE INDUSTRIES LTD</td>
        <td>3049</td>
        <td>PAGEIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3021</td>
        <td>PATANJALI</td>
        <td>500368</td>
        <td>Patanjali Foods</td>
        <td>Solvent Extraction</td>
        <td>RUCSOY</td>
        <td>PATANJALI FOODS LIMITED</td>
        <td>3050</td>
        <td>PATANJALI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3056</td>
        <td>PERSISTENT</td>
        <td>533179</td>
        <td>Persistent Sys</td>
        <td>Computers - Software - Large</td>
        <td>PERSYS</td>
        <td>PERSISTENT SYSTEMS LIMITED</td>
        <td>3051</td>
        <td>PERSISTENT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3058</td>
        <td>PETRONET</td>
        <td>532522</td>
        <td>Petronet LNG</td>
        <td>Miscellaneous</td>
        <td>PETLNG</td>
        <td>PETRONET LNG LIMITED</td>
        <td>3052</td>
        <td>PETRONET</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3068</td>
        <td>PHOENIXLTD</td>
        <td>503100</td>
        <td>Phoenix Mills</td>
        <td>Construction</td>
        <td>PHOMIL</td>
        <td>PHOENIX MILLS LTD</td>
        <td>3053</td>
        <td>PHOENIXLTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3079</td>
        <td>PIDILITIND</td>
        <td>500331</td>
        <td>Pidilite Inds.</td>
        <td>Chemicals</td>
        <td>PIDIND</td>
        <td>PIDILITE INDUSTRIES LTD</td>
        <td>3054</td>
        <td>PIDILITIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3086</td>
        <td>PEL</td>
        <td>500302</td>
        <td>Piramal Enterp.</td>
        <td>Finance &amp; Investments</td>
        <td>PIRENT</td>
        <td>PIRAMAL ENTERPRISES LIMITED</td>
        <td>3055</td>
        <td>PEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3087</td>
        <td>PPLPHARMA</td>
        <td>543635</td>
        <td>Piramal Pharma</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>PIRPHA</td>
        <td>PIRAMAL PHARMA LIMITED</td>
        <td>3056</td>
        <td>PPLPHARMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3108</td>
        <td>POLYMED</td>
        <td>531768</td>
        <td>Poly Medicure</td>
        <td>Healthcare</td>
        <td>POLMED</td>
        <td>POLY MEDICURE LTD</td>
        <td>3057</td>
        <td>POLYMED</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3109</td>
        <td>POLYCAB</td>
        <td>542652</td>
        <td>Polycab India</td>
        <td>Cables - Power</td>
        <td>POLI</td>
        <td>POLYCAB INDIA LIMITED</td>
        <td>3058</td>
        <td>POLYCAB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3123</td>
        <td>POONAWALLA</td>
        <td>524000</td>
        <td>Poonawalla Fin</td>
        <td>Finance &amp; Investments</td>
        <td>MAGFI</td>
        <td>POONAWALLA FINCORP LIMITED</td>
        <td>3059</td>
        <td>POONAWALLA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3131</td>
        <td>PFC</td>
        <td>532810</td>
        <td>Power Fin.Corpn.</td>
        <td>Finance - Term-Lending Institutions</td>
        <td>POWFIN</td>
        <td>POWER FINANCE CORPORATION LTD</td>
        <td>3060</td>
        <td>PFC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3132</td>
        <td>POWERGRID</td>
        <td>532898</td>
        <td>Power Grid Corpn</td>
        <td>Power Generation And Supply</td>
        <td>POWGRI</td>
        <td>POWER GRID CORPORATION OF INDI</td>
        <td>3061</td>
        <td>POWERGRID</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3140</td>
        <td>PRAJIND</td>
        <td>522205</td>
        <td>Praj Industries</td>
        <td>Engineering</td>
        <td>PRAIN</td>
        <td>PRAJ INDUSTRIES LIMITED</td>
        <td>3062</td>
        <td>PRAJIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3171</td>
        <td>PRESTIGE</td>
        <td>533274</td>
        <td>Prestige Estates</td>
        <td>Construction</td>
        <td>PREEST</td>
        <td>PRESTIGE ESTATES PROJECTS LIMI</td>
        <td>3063</td>
        <td>PRESTIGE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3185</td>
        <td>PRINCEPIPE</td>
        <td>542907</td>
        <td>Prince Pipes</td>
        <td>Plastics Products</td>
        <td>PRIPIP</td>
        <td>PRINCE PIPES AND FITTINGS LTD</td>
        <td>3064</td>
        <td>PRINCEPIPE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3187</td>
        <td>PRSMJOHNSN</td>
        <td>500338</td>
        <td>Prism Johnson</td>
        <td>Cement - North India</td>
        <td>PRICE</td>
        <td>PRISM JOHNSON LIMITED</td>
        <td>3065</td>
        <td>PRSMJOHNSN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2953</td>
        <td>PGHH</td>
        <td>500459</td>
        <td>P &amp; G Hygiene</td>
        <td>Personal Care - Multinational</td>
        <td>PROGAM</td>
        <td>PROCTER AND GAMBLE HYGIENE HEA</td>
        <td>3066</td>
        <td>PGHH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3224</td>
        <td>PNB</td>
        <td>532461</td>
        <td>Punjab Natl.Bank</td>
        <td>Banks - Public Sector</td>
        <td>PUNBAN</td>
        <td>PUNJAB NATIONAL BANK</td>
        <td>3067</td>
        <td>PNB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3245</td>
        <td>QUESS</td>
        <td>539978</td>
        <td>Quess Corp</td>
        <td>Diversified - Large</td>
        <td>QUECOR</td>
        <td>QUESS CORP LIMITED</td>
        <td>3068</td>
        <td>QUESS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3260</td>
        <td>RRKABEL</td>
        <td>543981</td>
        <td>R R Kabel</td>
        <td>Cables - Power</td>
        <td>RRKAB</td>
        <td>R R KABEL LTD</td>
        <td>3069</td>
        <td>RRKABEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3367</td>
        <td>RBLBANK</td>
        <td>540065</td>
        <td>RBL Bank</td>
        <td>Banks - Private Sector</td>
        <td>RBLBAN</td>
        <td>RBL BANK LIMITED</td>
        <td>3070</td>
        <td>RBLBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3376</td>
        <td>RECLTD</td>
        <td>532955</td>
        <td>REC Ltd</td>
        <td>Finance - Term-Lending Institutions</td>
        <td>RURELE</td>
        <td>REC LIMITED</td>
        <td>3071</td>
        <td>RECLTD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3422</td>
        <td>RHIM</td>
        <td>534076</td>
        <td>RHI Magnesita</td>
        <td>Refractories / Intermediates</td>
        <td>ORIREF</td>
        <td>RHI MAGNESITA INDIA LTD</td>
        <td>3072</td>
        <td>RHIM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3443</td>
        <td>RITES</td>
        <td>541556</td>
        <td>Rites</td>
        <td>Miscellaneous</td>
        <td>RITLIM</td>
        <td>RITES LIMITED</td>
        <td>3073</td>
        <td>RITES</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3276</td>
        <td>RADICO</td>
        <td>532497</td>
        <td>Radico Khaitan</td>
        <td>Breweries &amp; Distilleries</td>
        <td>RADKHA</td>
        <td>RADICO KHAITAN LTD</td>
        <td>3074</td>
        <td>RADICO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3284</td>
        <td>RVNL</td>
        <td>542649</td>
        <td>Rail Vikas</td>
        <td>Construction</td>
        <td>RAIVIK</td>
        <td>RAIL VIKAS NIGAM LIMITED</td>
        <td>3075</td>
        <td>RVNL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3285</td>
        <td>RAILTEL</td>
        <td>543265</td>
        <td>Railtel Corpn.</td>
        <td>Telecommunications - Service Provider</td>
        <td>RAICOR</td>
        <td>RAILTEL CORPORATION OF IND LTD</td>
        <td>3076</td>
        <td>RAILTEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3287</td>
        <td>RAINBOW</td>
        <td>543524</td>
        <td>Rainbow Child.</td>
        <td>Healthcare</td>
        <td>RAICHI</td>
        <td>RAINBOW CHILDRENS MEDICARE LTD</td>
        <td>3077</td>
        <td>RAINBOW</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3301</td>
        <td>RAJESHEXPO</td>
        <td>531500</td>
        <td>Rajesh Exports</td>
        <td>Diamond Cutting / Jewellery</td>
        <td>RAJEXP</td>
        <td>RAJESH EXPORTS LIMITED</td>
        <td>3078</td>
        <td>RAJESHEXPO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3331</td>
        <td>RKFORGE</td>
        <td>532527</td>
        <td>Ramkrishna Forg.</td>
        <td>Castings &amp; Forgings</td>
        <td>RAMFOR</td>
        <td>RAMKRISHNA FORGINGS LIMITED</td>
        <td>3079</td>
        <td>RKFORGE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3253</td>
        <td>RCF</td>
        <td>524230</td>
        <td>R C F</td>
        <td>Fertilizers</td>
        <td>RCF</td>
        <td>RASHTRIYA CHEMICALS &amp; FERTILIZ</td>
        <td>3080</td>
        <td>RCF</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3354</td>
        <td>RATNAMANI</td>
        <td>520111</td>
        <td>Ratnamani Metals</td>
        <td>Steel - Medium / Small</td>
        <td>RATMET</td>
        <td>RATNAMANI METALS &amp; TUBES LTD</td>
        <td>3081</td>
        <td>RATNAMANI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3356</td>
        <td>RTNINDIA</td>
        <td>534597</td>
        <td>RattanIndia Ent</td>
        <td>Miscellaneous</td>
        <td>RATINF</td>
        <td>RATTANINDIA ENTERPRISES LTD</td>
        <td>3082</td>
        <td>RTNINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3365</td>
        <td>RAYMOND</td>
        <td>500330</td>
        <td>Raymond</td>
        <td>Construction</td>
        <td>RAYMON</td>
        <td>RAYMOND LIMITED</td>
        <td>3083</td>
        <td>RAYMOND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3377</td>
        <td>REDINGTON</td>
        <td>532805</td>
        <td>Redington</td>
        <td>Trading</td>
        <td>REDIND</td>
        <td>REDINGTON LIMITED</td>
        <td>3084</td>
        <td>REDINGTON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3395</td>
        <td>RELIANCE</td>
        <td>500325</td>
        <td>Reliance Industr</td>
        <td>Refineries</td>
        <td>RELIND</td>
        <td>RELIANCE INDUSTRIES</td>
        <td>3085</td>
        <td>RELIANCE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3413</td>
        <td>RBA</td>
        <td>543248</td>
        <td>Restaurant Brand</td>
        <td>Hotels</td>
        <td>BURKIN</td>
        <td>RESTAURANT BRANDS ASIA LIMITED</td>
        <td>3086</td>
        <td>RBA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3466</td>
        <td>ROUTE</td>
        <td>543228</td>
        <td>Route Mobile</td>
        <td>Computers - Software - Medium / Small</td>
        <td>ROUMOB</td>
        <td>ROUTE MOBILE LTD</td>
        <td>3087</td>
        <td>ROUTE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3648</td>
        <td>SBFC</td>
        <td>543959</td>
        <td>SBFC Finance</td>
        <td>Finance &amp; Investments</td>
        <td>SBFFIN</td>
        <td>SBFC FINANCE LIMITED</td>
        <td>3088</td>
        <td>SBFC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3649</td>
        <td>SBICARD</td>
        <td>543066</td>
        <td>SBI Cards</td>
        <td>Finance &amp; Investments</td>
        <td>SBICAR</td>
        <td>SBI CARDS AND PAYMENT SERV LTD</td>
        <td>3089</td>
        <td>SBICARD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3650</td>
        <td>SBILIFE</td>
        <td>540719</td>
        <td>SBI Life Insuran</td>
        <td>Finance &amp; Investments</td>
        <td>SBILIF</td>
        <td>SBI LIFE INSURANCE COMPANY LTD</td>
        <td>3090</td>
        <td>SBILIFE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3887</td>
        <td>SJVN</td>
        <td>533206</td>
        <td>SJVN</td>
        <td>Power Generation And Supply</td>
        <td>SJVLIM</td>
        <td>SATLUJ JAL VIDYUT NIGAM LTD</td>
        <td>3091</td>
        <td>SJVN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3888</td>
        <td>SKFINDIA</td>
        <td>500472</td>
        <td>SKF India</td>
        <td>Bearings</td>
        <td>SKFIND</td>
        <td>SKF INDIA LIMITED</td>
        <td>3092</td>
        <td>SKFINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3982</td>
        <td>SRF</td>
        <td>503806</td>
        <td>SRF</td>
        <td>Chemicals</td>
        <td>SRF</td>
        <td>SRF LIMITED</td>
        <td>3093</td>
        <td>SRF</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3531</td>
        <td>SAFARI</td>
        <td>523025</td>
        <td>Safari Inds.</td>
        <td>Moulded Luggage</td>
        <td>SAFIND</td>
        <td>SAFARI INDUSTRIES INDIA LTD</td>
        <td>3094</td>
        <td>SAFARI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3578</td>
        <td>MOTHERSON</td>
        <td>517334</td>
        <td>Samvardh. Mothe.</td>
        <td>Auto Ancillaries</td>
        <td>MOTSUM</td>
        <td>SAMVARDHANA MOTHERSON INT LTD</td>
        <td>3095</td>
        <td>MOTHERSON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3601</td>
        <td>SANOFI</td>
        <td>500674</td>
        <td>Sanofi India</td>
        <td>Pharmaceuticals - Multinational</td>
        <td>SANOFI</td>
        <td>SANOFI INDIA LTD</td>
        <td>3096</td>
        <td>SANOFI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3606</td>
        <td>SAPPHIRE</td>
        <td>543397</td>
        <td>Sapphire Foods</td>
        <td>Hotels</td>
        <td>SAPFOO</td>
        <td>SAPPHIRE FOODS INDIA LIMITED</td>
        <td>3097</td>
        <td>SAPPHIRE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3615</td>
        <td>SAREGAMA</td>
        <td>532163</td>
        <td>Saregama India</td>
        <td>Entertainment / Electronic Media Software</td>
        <td>SAREIN</td>
        <td>SAREGAMA INDIA LIMITED</td>
        <td>3098</td>
        <td>SAREGAMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3657</td>
        <td>SCHAEFFLER</td>
        <td>505790</td>
        <td>Schaeffler India</td>
        <td>Bearings</td>
        <td>FAGBEA</td>
        <td>SCHAEFFLER INDIA LIMITED</td>
        <td>3099</td>
        <td>SCHAEFFLER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3658</td>
        <td>SCHNEIDER</td>
        <td>534139</td>
        <td>Schneider Elect.</td>
        <td>Electric Equipment</td>
        <td>SCHELE</td>
        <td>SCHNEIDER ELECTRIC INFRA LTD</td>
        <td>3100</td>
        <td>SCHNEIDER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3784</td>
        <td>SHREECEM</td>
        <td>500387</td>
        <td>Shree Cement</td>
        <td>Cement - North India</td>
        <td>SHRCEM</td>
        <td>SHREE CEMENTS LTD</td>
        <td>3101</td>
        <td>SHREECEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3704</td>
        <td>RENUKA</td>
        <td>532670</td>
        <td>Sh.Renuka Sugar</td>
        <td>Sugar</td>
        <td>RENSUG</td>
        <td>SHREE RENUKA SUGARS LTD</td>
        <td>3102</td>
        <td>RENUKA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3819</td>
        <td>SHRIRAMFIN</td>
        <td>511218</td>
        <td>Shriram Finance</td>
        <td>Finance &amp; Investments</td>
        <td>SHRTRA</td>
        <td>SHRIRAM FINANCE LIMITED</td>
        <td>3103</td>
        <td>SHRIRAMFIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3831</td>
        <td>SHYAMMETL</td>
        <td>543299</td>
        <td>Shyam Metalics</td>
        <td>Steel - Large</td>
        <td>SHYMET</td>
        <td>SHYAM METALICS AND ENERGY LTD</td>
        <td>3104</td>
        <td>SHYAMMETL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3842</td>
        <td>SIEMENS</td>
        <td>500550</td>
        <td>Siemens</td>
        <td>Electric Equipment</td>
        <td>SIEMEN</td>
        <td>SIEMENS LTD</td>
        <td>3105</td>
        <td>SIEMENS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3845</td>
        <td>SIGNATURE</td>
        <td>543990</td>
        <td>SignatureGlobal</td>
        <td>Construction</td>
        <td>SIGI</td>
        <td>SIGNATUREGLOBAL INDIA LTD</td>
        <td>3106</td>
        <td>SIGNATURE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3912</td>
        <td>SOBHA</td>
        <td>532784</td>
        <td>Sobha</td>
        <td>Construction</td>
        <td>SOBDEV</td>
        <td>SOBHA LIMITED</td>
        <td>3107</td>
        <td>SOBHA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3919</td>
        <td>SOLARINDS</td>
        <td>532725</td>
        <td>Solar Industries</td>
        <td>Chemicals</td>
        <td>SOLIN</td>
        <td>SOLAR INDUSTRIES INDIA LIMITED</td>
        <td>3108</td>
        <td>SOLARINDS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3931</td>
        <td>SONACOMS</td>
        <td>543300</td>
        <td>Sona BLW Precis.</td>
        <td>Auto Ancillaries</td>
        <td>SONBLW</td>
        <td>SONA BLW PRECISION FORGINGS</td>
        <td>3109</td>
        <td>SONACOMS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3937</td>
        <td>SONATSOFTW</td>
        <td>532221</td>
        <td>Sonata Software</td>
        <td>Computers - Software - Medium / Small</td>
        <td>SONSOF</td>
        <td>SONATA SOFTWARE LIMITED</td>
        <td>3110</td>
        <td>SONATSOFTW</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4007</td>
        <td>STARHEALTH</td>
        <td>543412</td>
        <td>Star Health Insu</td>
        <td>Finance &amp; Investments</td>
        <td>STAHEA</td>
        <td>STAR HEALTH ALLIED INS CO LTD</td>
        <td>3111</td>
        <td>STARHEALTH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3997</td>
        <td>SBIN</td>
        <td>500112</td>
        <td>St Bk of India</td>
        <td>Banks - Public Sector</td>
        <td>STABAN</td>
        <td>STATE BANK OF INDIA</td>
        <td>3112</td>
        <td>SBIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3498</td>
        <td>SAIL</td>
        <td>500113</td>
        <td>S A I L</td>
        <td>Steel - Large</td>
        <td>SAIL</td>
        <td>STEEL AUTHORITY OF INDIA LTD</td>
        <td>3113</td>
        <td>SAIL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4028</td>
        <td>SWSOLAR</td>
        <td>542760</td>
        <td>Sterling &amp; Wils.</td>
        <td>Engineering - Turnkey Services</td>
        <td>STEWIL</td>
        <td>STERLING WILSON REN ENERGY</td>
        <td>3114</td>
        <td>SWSOLAR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4032</td>
        <td>STLTECH</td>
        <td>532374</td>
        <td>Sterlite Tech.</td>
        <td>Cables - Telephone</td>
        <td>STETEC</td>
        <td>STERLITE TECHNOLOGIES LIMITED</td>
        <td>3115</td>
        <td>STLTECH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4058</td>
        <td>SUMICHEM</td>
        <td>542920</td>
        <td>Sumitomo Chemi.</td>
        <td>Pesticides / Agrochemicals - Indian</td>
        <td>SUMCH</td>
        <td>SUMITOMO CHEMICAL INDIA LTD</td>
        <td>3116</td>
        <td>SUMICHEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>3956</td>
        <td>SPARC</td>
        <td>532872</td>
        <td>SPARC</td>
        <td>Miscellaneous</td>
        <td>SUNADV</td>
        <td>SUN PHARMA ADVANCED RESEARCH C</td>
        <td>3117</td>
        <td>SPARC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4061</td>
        <td>SUNPHARMA</td>
        <td>524715</td>
        <td>Sun Pharma.Inds.</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>SUNPHA</td>
        <td>SUN PHARMACEUTICAL INDUSTRIES</td>
        <td>3118</td>
        <td>SUNPHARMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4063</td>
        <td>SUNTV</td>
        <td>532733</td>
        <td>Sun TV Network</td>
        <td>Entertainment / Electronic Media Software</td>
        <td>SUNTV</td>
        <td>SUN TV NETWORK LIMITED</td>
        <td>3119</td>
        <td>SUNTV</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4069</td>
        <td>SUNDARMFIN</td>
        <td>590071</td>
        <td>Sundaram Finance</td>
        <td>Finance &amp; Investments</td>
        <td>SUNFIN</td>
        <td>SUNDARAM FINANCE LTD</td>
        <td>3120</td>
        <td>SUNDARMFIN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4071</td>
        <td>SUNDRMFAST</td>
        <td>500403</td>
        <td>Sundram Fasten.</td>
        <td>Auto Ancillaries</td>
        <td>SUNFAS</td>
        <td>SUNDRAM FASTENERS LIMITED</td>
        <td>3121</td>
        <td>SUNDRMFAST</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4086</td>
        <td>SUNTECK</td>
        <td>512179</td>
        <td>Sunteck Realty</td>
        <td>Construction</td>
        <td>SUNRE</td>
        <td>SUNTECK REALTY LIMITED</td>
        <td>3122</td>
        <td>SUNTECK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4103</td>
        <td>SUPREMEIND</td>
        <td>509930</td>
        <td>Supreme Inds.</td>
        <td>Plastics Products</td>
        <td>SUPIND</td>
        <td>SUPREME INDUSTRIES LTD</td>
        <td>3123</td>
        <td>SUPREMEIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4129</td>
        <td>SUVENPHAR</td>
        <td>543064</td>
        <td>Suven Pharma</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>SUVPH</td>
        <td>SUVEN PHARMACEUTICALS LIMITED</td>
        <td>3124</td>
        <td>SUVENPHAR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4134</td>
        <td>SUZLON</td>
        <td>532667</td>
        <td>Suzlon Energy</td>
        <td>Electric Equipment</td>
        <td>SUZENE</td>
        <td>SUZLON ENERGY LIMITED</td>
        <td>3125</td>
        <td>SUZLON</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4146</td>
        <td>SWANENERGY</td>
        <td>503310</td>
        <td>Swan Energy</td>
        <td>Diversified - Medium / Small</td>
        <td>SWAENE</td>
        <td>SWAN ENERGY LTD</td>
        <td>3126</td>
        <td>SWANENERGY</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4169</td>
        <td>SYNGENE</td>
        <td>539268</td>
        <td>Syngene Intl.</td>
        <td>Miscellaneous</td>
        <td>SYNINT</td>
        <td>SYNGENE INTERNATIONAL LTD</td>
        <td>3127</td>
        <td>SYNGENE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4172</td>
        <td>SYRMA</td>
        <td>543573</td>
        <td>Syrma SGS Tech.</td>
        <td>Electronics - Components</td>
        <td>SYRTEC</td>
        <td>SYRMA SGS TECHNOLOGY LIMITE</td>
        <td>3128</td>
        <td>SYRMA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4390</td>
        <td>TV18BRDCST</td>
        <td>532800</td>
        <td>TV18 Broadcast</td>
        <td>Entertainment / Electronic Media Software</td>
        <td>TV18BR</td>
        <td>TV18 BROADCAST LIMITED</td>
        <td>3129</td>
        <td>TV18BRDCST</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4393</td>
        <td>TVSMOTOR</td>
        <td>532343</td>
        <td>TVS Motor Co.</td>
        <td>Automobiles - Motorcycles / Mopeds</td>
        <td>TVSMOT</td>
        <td>TVS MOTOR COMPANY LIMITED</td>
        <td>3130</td>
        <td>TVSMOTOR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4395</td>
        <td>TVSSCS</td>
        <td>543965</td>
        <td>TVS Supply</td>
        <td>Miscellaneous</td>
        <td>TVSSUP</td>
        <td>TVS SUPPLY CHAIN SOLUTIONS LTD</td>
        <td>3131</td>
        <td>TVSSCS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4179</td>
        <td>TMB</td>
        <td>543596</td>
        <td>T N Merc. Bank</td>
        <td>Banks - Private Sector</td>
        <td>TAMMER</td>
        <td>TAMILNAD MERCANTILE BANK LTD</td>
        <td>3132</td>
        <td>TMB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4201</td>
        <td>TANLA</td>
        <td>532790</td>
        <td>Tanla Platforms</td>
        <td>Computers - Software - Medium / Small</td>
        <td>TANSOL</td>
        <td>TANLA PLATFORMS LIMITED</td>
        <td>3133</td>
        <td>TANLA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4215</td>
        <td>TATACHEM</td>
        <td>500770</td>
        <td>Tata Chemicals</td>
        <td>Chemicals</td>
        <td>TATCHE</td>
        <td>TATA CHEMICALS LTD</td>
        <td>3134</td>
        <td>TATACHEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4216</td>
        <td>TATACOMM</td>
        <td>500483</td>
        <td>Tata Comm</td>
        <td>Telecommunications - Service Provider</td>
        <td>TATCOM</td>
        <td>TATA COMMUNICATIONS LIMITED</td>
        <td>3135</td>
        <td>TATACOMM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4240</td>
        <td>TCS</td>
        <td>532540</td>
        <td>TCS</td>
        <td>Computers - Software - Large</td>
        <td>TCS</td>
        <td>TATA CONSULTANCY SERVICES LTD</td>
        <td>3136</td>
        <td>TCS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4217</td>
        <td>TATACONSUM</td>
        <td>500800</td>
        <td>Tata Consumer</td>
        <td>Tea</td>
        <td>TATGLO</td>
        <td>TATA CONSUMER PRODUCTS LIMITED</td>
        <td>3137</td>
        <td>TATACONSUM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4218</td>
        <td>TATAELXSI</td>
        <td>500408</td>
        <td>Tata Elxsi</td>
        <td>Computers - Software - Medium / Small</td>
        <td>TATELX</td>
        <td>TATA ELXSI LIMITED</td>
        <td>3138</td>
        <td>TATAELXSI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4219</td>
        <td>TATAINVEST</td>
        <td>501301</td>
        <td>Tata Inv.Corpn.</td>
        <td>Finance &amp; Investments</td>
        <td>TATINV</td>
        <td>TATA INVESTMENT CORPORATION LT</td>
        <td>3139</td>
        <td>TATAINVEST</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4220</td>
        <td>TATAMOTORS</td>
        <td>500570</td>
        <td>Tata Motors</td>
        <td>Automobiles - LCVs / HCVs</td>
        <td>TATMOT</td>
        <td>TATA MOTORS LIMITED</td>
        <td>3141</td>
        <td>TATAMOTORS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4221</td>
        <td>TATAPOWER</td>
        <td>500400</td>
        <td>Tata Power Co.</td>
        <td>Power Generation And Supply</td>
        <td>TATPOW</td>
        <td>TATA POWER CO LTD</td>
        <td>3142</td>
        <td>TATAPOWER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4222</td>
        <td>TATASTEEL</td>
        <td>500470</td>
        <td>Tata Steel</td>
        <td>Steel - Large</td>
        <td>TATSTE</td>
        <td>TATA STEEL LIMITED</td>
        <td>3143</td>
        <td>TATASTEEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4223</td>
        <td>TATATECH</td>
        <td>544028</td>
        <td>Tata Technolog.</td>
        <td>Computers - Software - Medium / Small</td>
        <td>TATTEC</td>
        <td>TATA TECHNOLOGIES LIMITED</td>
        <td>3144</td>
        <td>TATATECH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4224</td>
        <td>TTML</td>
        <td>532371</td>
        <td>Tata Tele. Mah.</td>
        <td>Telecommunications - Service Provider</td>
        <td>TATTE</td>
        <td>TATA TELESERVICES MAHARASHTRA</td>
        <td>3145</td>
        <td>TTML</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4244</td>
        <td>TECHM</td>
        <td>532755</td>
        <td>Tech Mahindra</td>
        <td>Computers - Software - Large</td>
        <td>TECMAH</td>
        <td>TECH MAHINDRA LIMITED</td>
        <td>3146</td>
        <td>TECHM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4255</td>
        <td>TEJASNET</td>
        <td>540595</td>
        <td>Tejas Networks</td>
        <td>Telecommunications - Equipment</td>
        <td>TEJNET</td>
        <td>TEJAS NETWORKS LIMITED</td>
        <td>3147</td>
        <td>TEJASNET</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>2798</td>
        <td>NIACL</td>
        <td>540769</td>
        <td>New India Assura</td>
        <td>Finance &amp; Investments</td>
        <td>NEWIN</td>
        <td>THE NEW INDIA ASSURANCE CO LTD</td>
        <td>3148</td>
        <td>NIACL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4279</td>
        <td>RAMCOCEM</td>
        <td>500260</td>
        <td>The Ramco Cement</td>
        <td>Cement - South India</td>
        <td>RAMCEM</td>
        <td>THE RAMCO CEMENTS LIMITED</td>
        <td>3149</td>
        <td>RAMCOCEM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4283</td>
        <td>THERMAX</td>
        <td>500411</td>
        <td>Thermax</td>
        <td>Engineering</td>
        <td>THERMA</td>
        <td>THERMAX LTD</td>
        <td>3150</td>
        <td>THERMAX</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4305</td>
        <td>TIMKEN</td>
        <td>522113</td>
        <td>Timken India</td>
        <td>Bearings</td>
        <td>TIMIND</td>
        <td>TIMKEN INDIA LIMITED</td>
        <td>3151</td>
        <td>TIMKEN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4316</td>
        <td>TITAGARH</td>
        <td>532966</td>
        <td>Titagarh Rail</td>
        <td>Engineering</td>
        <td>TITWAG</td>
        <td>TITAGARH RAIL SYSTEMS LIMITED</td>
        <td>3152</td>
        <td>TITAGARH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4318</td>
        <td>TITAN</td>
        <td>500114</td>
        <td>Titan Company</td>
        <td>Diamond Cutting / Jewellery</td>
        <td>TITIND</td>
        <td>TITAN COMPANY LIMITED</td>
        <td>3153</td>
        <td>TITAN</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4325</td>
        <td>TORNTPHARM</td>
        <td>500420</td>
        <td>Torrent Pharma.</td>
        <td>Pharmaceuticals - Indian - Formulations</td>
        <td>TORPHA</td>
        <td>TORRENT PHARMACEUTICALS LTD</td>
        <td>3154</td>
        <td>TORNTPHARM</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4326</td>
        <td>TORNTPOWER</td>
        <td>532779</td>
        <td>Torrent Power</td>
        <td>Power Generation And Supply</td>
        <td>TORPOW</td>
        <td>TORRENT POWER LIMITED</td>
        <td>3155</td>
        <td>TORNTPOWER</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4353</td>
        <td>TRENT</td>
        <td>500251</td>
        <td>Trent</td>
        <td>Trading</td>
        <td>TRENT</td>
        <td>TRENT LTD</td>
        <td>3156</td>
        <td>TRENT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4357</td>
        <td>TRIDENT</td>
        <td>521064</td>
        <td>Trident</td>
        <td>Textiles - Cotton/Blended</td>
        <td>TRILTD</td>
        <td>TRIDENT LTD</td>
        <td>3157</td>
        <td>TRIDENT</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4371</td>
        <td>TRIVENI</td>
        <td>532356</td>
        <td>Triven.Engg.Ind.</td>
        <td>Sugar</td>
        <td>TRIENG</td>
        <td>TRIVENI ENGINEERING &amp; INDUSTRI</td>
        <td>3158</td>
        <td>TRIVENI</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4374</td>
        <td>TRITURBINE</td>
        <td>533655</td>
        <td>Triveni Turbine</td>
        <td>Electric Equipment</td>
        <td>TRITUR</td>
        <td>TRIVENI TURBINE LIMITED</td>
        <td>3159</td>
        <td>TRITURBINE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4382</td>
        <td>TIINDIA</td>
        <td>540762</td>
        <td>Tube Investments</td>
        <td>Steel - Large</td>
        <td>TUBIN</td>
        <td>TUBE INVESTMENTS OF INDIA LTD</td>
        <td>3160</td>
        <td>TIINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4402</td>
        <td>UCOBANK</td>
        <td>532505</td>
        <td>UCO Bank</td>
        <td>Banks - Public Sector</td>
        <td>UCOBAN</td>
        <td>UCO BANK</td>
        <td>3161</td>
        <td>UCOBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4460</td>
        <td>UNOMINDA</td>
        <td>532539</td>
        <td>Uno Minda</td>
        <td>Auto Ancillaries</td>
        <td>MININD</td>
        <td>UNO Minda Limited</td>
        <td>3162</td>
        <td>UNOMINDA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4462</td>
        <td>UPL</td>
        <td>512070</td>
        <td>UPL</td>
        <td>Pesticides / Agrochemicals - Indian</td>
        <td>UNIP</td>
        <td>UPL LIMITED</td>
        <td>3163</td>
        <td>UPL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4474</td>
        <td>UTIAMC</td>
        <td>543238</td>
        <td>UTI AMC</td>
        <td>Finance &amp; Investments</td>
        <td>UTIAMC</td>
        <td>UTI ASSET MANAGEMENT COM LTD</td>
        <td>3164</td>
        <td>UTIAMC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4411</td>
        <td>UJJIVANSFB</td>
        <td>542904</td>
        <td>Ujjivan Small</td>
        <td>Banks - Private Sector</td>
        <td>UJJSMA</td>
        <td>UJJIVAN SMALL FINANCE BANK LTD</td>
        <td>3165</td>
        <td>UJJIVANSFB</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4415</td>
        <td>ULTRACEMCO</td>
        <td>532538</td>
        <td>UltraTech Cem.</td>
        <td>Cement - North India</td>
        <td>ULTCEM</td>
        <td>ULTRATECH CEMENT LIMITED</td>
        <td>3166</td>
        <td>ULTRACEMCO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4427</td>
        <td>UNIONBANK</td>
        <td>532477</td>
        <td>Union Bank (I)</td>
        <td>Banks - Public Sector</td>
        <td>UNIBAN</td>
        <td>UNION BANK OF INDIA</td>
        <td>3167</td>
        <td>UNIONBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4439</td>
        <td>UBL</td>
        <td>532478</td>
        <td>United Breweries</td>
        <td>Breweries &amp; Distilleries</td>
        <td>UNIBR</td>
        <td>UNITED BREWERIES LTD</td>
        <td>3168</td>
        <td>UBL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4447</td>
        <td>UNITDSPR</td>
        <td>532432</td>
        <td>United Spirits</td>
        <td>Breweries &amp; Distilleries</td>
        <td>UNISPI</td>
        <td>UNITED SPIRITS LIMITED</td>
        <td>3169</td>
        <td>UNITDSPR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4471</td>
        <td>USHAMART</td>
        <td>517146</td>
        <td>Usha Martin</td>
        <td>Steel - Medium / Small</td>
        <td>USHMA</td>
        <td>USHA MARTIN LIMITED</td>
        <td>3170</td>
        <td>USHAMART</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4486</td>
        <td>VGUARD</td>
        <td>532953</td>
        <td>V-Guard Industri</td>
        <td>Electric Equipment</td>
        <td>VGUARD</td>
        <td>V-GUARD INDUSTRIES LIMITED</td>
        <td>3171</td>
        <td>VGUARD</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4482</td>
        <td>VIPIND</td>
        <td>507880</td>
        <td>V I P Inds.</td>
        <td>Moulded Luggage</td>
        <td>VIPIND</td>
        <td>VIP INDUSTRIES LTD</td>
        <td>3172</td>
        <td>VIPIND</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4497</td>
        <td>VAIBHAVGBL</td>
        <td>532156</td>
        <td>Vaibhav Global</td>
        <td>Diamond Cutting / Jewellery</td>
        <td>VAIGLO</td>
        <td>VAIBHAV GLOBAL LIMITED</td>
        <td>3173</td>
        <td>VAIBHAVGBL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4521</td>
        <td>VTL</td>
        <td>502986</td>
        <td>Vardhman Textile</td>
        <td>Textiles - Cotton/Blended</td>
        <td>VARTEX</td>
        <td>VARDHMAN TEXTILES LIMTED</td>
        <td>3174</td>
        <td>VTL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4523</td>
        <td>VARROC</td>
        <td>541578</td>
        <td>Varroc Engineer</td>
        <td>Auto Ancillaries</td>
        <td>VARENG</td>
        <td>VARROC ENGINEERING LIMITED</td>
        <td>3175</td>
        <td>VARROC</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4524</td>
        <td>VBL</td>
        <td>540180</td>
        <td>Varun Beverages</td>
        <td>Food - Processing - Indian</td>
        <td>VARBEV</td>
        <td>VARUN BEVERAGES LIMITED</td>
        <td>3176</td>
        <td>VBL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4540</td>
        <td>MANYAVAR</td>
        <td>543463</td>
        <td>Vedant Fashions</td>
        <td>Textiles - Products</td>
        <td>VEDFAS</td>
        <td>VEDANT FASHIONS LIMITED</td>
        <td>3177</td>
        <td>MANYAVAR</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4541</td>
        <td>VEDL</td>
        <td>500295</td>
        <td>Vedanta</td>
        <td>Mining / Minerals / Metals</td>
        <td>VEDLIM</td>
        <td>VEDANTA LIMITED</td>
        <td>3178</td>
        <td>VEDL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4577</td>
        <td>VIJAYA</td>
        <td>543350</td>
        <td>Vijaya Diagnost.</td>
        <td>Healthcare</td>
        <td>VIJDIA</td>
        <td>VIJAYA DIAGNOSTIC CENTRE LTD</td>
        <td>3179</td>
        <td>VIJAYA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4648</td>
        <td>IDEA</td>
        <td>532822</td>
        <td>Vodafone Idea</td>
        <td>Telecommunications - Service Provider</td>
        <td>IDECEL</td>
        <td>VODAFONE IDEA LIMITED</td>
        <td>3180</td>
        <td>IDEA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4652</td>
        <td>VOLTAS</td>
        <td>500575</td>
        <td>Voltas</td>
        <td>Air-conditioners</td>
        <td>VOLTAS</td>
        <td>VOLTAS LTD</td>
        <td>3181</td>
        <td>VOLTAS</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4686</td>
        <td>WELCORP</td>
        <td>532144</td>
        <td>Welspun Corp</td>
        <td>Steel - Large</td>
        <td>WELCOR</td>
        <td>WELSPUN CORP LIMITED</td>
        <td>3182</td>
        <td>WELCORP</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4689</td>
        <td>WELSPUNLIV</td>
        <td>514162</td>
        <td>Welspun Living</td>
        <td>Textiles - Products</td>
        <td>WELIND</td>
        <td>WELSPUN LIVING LIMITED</td>
        <td>3183</td>
        <td>WELSPUNLIV</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4696</td>
        <td>WESTLIFE</td>
        <td>505533</td>
        <td>Westlife Food</td>
        <td>Hotels</td>
        <td>WESDEV</td>
        <td>WESTLIFE FOODWORLD LIMITED</td>
        <td>3184</td>
        <td>WESTLIFE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4699</td>
        <td>WHIRLPOOL</td>
        <td>500238</td>
        <td>Whirlpool India</td>
        <td>Domestic Appliances</td>
        <td>WHIIND</td>
        <td>WHIRLPOOL OF INDIA LTD</td>
        <td>3185</td>
        <td>WHIRLPOOL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4713</td>
        <td>WIPRO</td>
        <td>507685</td>
        <td>Wipro</td>
        <td>Computers - Software - Large</td>
        <td>WIPRO</td>
        <td>WIPRO LTD</td>
        <td>3186</td>
        <td>WIPRO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4746</td>
        <td>YESBANK</td>
        <td>532648</td>
        <td>Yes Bank</td>
        <td>Banks - Private Sector</td>
        <td>YESBAN</td>
        <td>YES BANK LIMITED</td>
        <td>3187</td>
        <td>YESBANK</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4773</td>
        <td>ZFCVINDIA</td>
        <td>533023</td>
        <td>ZF Commercial</td>
        <td>Auto Ancillaries</td>
        <td>WABIND</td>
        <td>ZF COMMERCIAL VEHICLE CONTROL</td>
        <td>3188</td>
        <td>ZFCVINDIA</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4761</td>
        <td>ZEEL</td>
        <td>505537</td>
        <td>Zee Entertainmen</td>
        <td>Entertainment / Electronic Media Software</td>
        <td>ZEEENT</td>
        <td>ZEE ENTERTAINMENT ENTERPRISES</td>
        <td>3189</td>
        <td>ZEEL</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4772</td>
        <td>ZENSARTECH</td>
        <td>504067</td>
        <td>Zensar Tech.</td>
        <td>Computers - Software - Medium / Small</td>
        <td>ZENTE</td>
        <td>ZENSAR TECHNOLOGIES LIMITED</td>
        <td>3190</td>
        <td>ZENSARTECH</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4780</td>
        <td>ZOMATO</td>
        <td>543320</td>
        <td>Zomato Ltd</td>
        <td>Miscellaneous</td>
        <td>ZOMLIM</td>
        <td>ZOMATO LIMITED</td>
        <td>3191</td>
        <td>ZOMATO</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>4784</td>
        <td>ZYDUSLIFE</td>
        <td>532321</td>
        <td>Zydus Lifesci.</td>
        <td>Pharmaceuticals - Indian - Bulk Drugs &amp; Formln</td>
        <td>CADHEA</td>
        <td>ZYDUS LIFESCIENCES LIMITED</td>
        <td>3192</td>
        <td>ZYDUSLIFE</td>
        <td>Nifty500</td>
        </tr>
        <tr>
        <td>1121</td>
        <td>ECLERX</td>
        <td>532927</td>
        <td>eClerx Services</td>
        <td>Computers - Software - Medium / Small</td>
        <td>ECLSER</td>
        <td>ECLERX SERVICES LIMITED</td>
        <td>3193</td>
        <td>ECLERX</td>
        <td>Nifty500</td>
        </tr>
    </tbody>
    </table>
    """
    return tbl    