<?php

function listfiles()
{
    //echo "The Directory is " . $tdir;
	$tdir="C:\Users\Rampal\Downloads";
    // Open a directory, and read its contents
    if (is_dir($tdir)) {
        if ($dh = opendir($tdir)) {
            $s = "";
            $ctr = 1;
			echo "<table class='table'>";
            while (($file = readdir($dh)) !== false) {
                //echo "filename:" . $file . "<br>";
                $filed = $ctr . "-" . $file;
                if (($file == "." or $file == ".." or $file=="Deleted") == false) {
                    if ($ctr==1)
                    {
                        $firstfile = "/onedrive/iMate-Video/". $file;
                    }
                    #$s = $s . sprintf("<option value='%s'>%s</option>", $file, $filed);
					$f=$tdir . "\\" . $file;
					$det=stat($f);
					echo var_dump($det);
					//echo "<tr><td>" . $det . "</tr></td>";
                    $ctr++;
                }
            }
			echo "</table";
            closedir($dh);
            $GLOBALS['seloptions'] = $s;
        }
    } else {
        echo "not sure if " . $tdir . "is a directory";
    }
}
?>

