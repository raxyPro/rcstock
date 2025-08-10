-- phpMyAdmin SQL Dump
-- version 5.0.1
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1
-- Generation Time: May 30, 2020 at 09:13 AM
-- Server version: 10.4.11-MariaDB
-- PHP Version: 7.3.14

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
SET AUTOCOMMIT = 0;
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- Database: `rcpro`
--

-- --------------------------------------------------------

--
-- Table structure for table `task`
--

CREATE TABLE `task` (
  `id` int(11) NOT NULL,
  `tgrp` varchar(10) NOT NULL,
  `tdesc` varchar(254) NOT NULL,
  `tdate` datetime NOT NULL,
  `tstatus` varchar(10) NOT NULL,
  `tremark` varchar(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

--
-- Dumping data for table `task`
--

INSERT INTO `task` (`id`, `tgrp`, `tdesc`, `tdate`, `tstatus`, `tremark`) VALUES
(1, 'HomeAdmin', '46', '0000-00-00 00:00:00', 'Done', '\r'),
(2, 'LifeAdmin', 'Georgia Expense Tracking', '0000-00-00 00:00:00', 'Done', 'Home\r'),
(3, 'HomeAdmin', 'raghu tablet SIM', '0000-00-00 00:00:00', 'Done', 'Not required as wifi available\r'),
(4, 'HomeAdmin', 'Meet Dr. Motiyani', '0000-00-00 00:00:00', 'Done', '\r'),
(5, 'StockAdmin', '\"Chestlind ', '0000-00-00 00:00:00', '', ''),
(0, ' A-12', ' Sector - 1', '0000-00-00 00:00:00', '', ''),
(0, ' Delhi', ' India', '0000-00-00 00:00:00', '', ''),
(0, '25-Dec-19', 'Done', '0000-00-00 00:00:00', '', ''),
(6, 'StockAdmin', 'Essar Steel - lost the chance the company is delisted and sold', '0000-00-00 00:00:00', 'Done', 'now nothing can be done with the share\r'),
(7, 'BankAdmin', '\"Close the ADIB Etisalat Card', '0000-00-00 00:00:00', '10-Feb-20', ''),
(8, 'BankAdmin', '\"Close the ADIB SPICE Card', '0000-00-00 00:00:00', '20-Feb-20', ''),
(9, 'Office', 'Lamya Tasks', '0000-00-00 00:00:00', '', '\r'),
(10, 'Office', 'T24 CR For Ben Charges', '0000-00-00 00:00:00', '', '\r'),
(11, 'LifeAdmin', 'Activate Entertainer', '0000-00-00 00:00:00', '', '\r'),
(12, 'LifeAdmin', 'Unsubscribe ozee', '0000-00-00 00:00:00', '', '\r'),
(13, 'BankAdmin', 'LIC India Payment', '0000-00-00 00:00:00', 'Done', '\r'),
(14, 'Insurance', 'LIC Int - Jigu Edu - 1106', '0000-00-00 00:00:00', '', 'Home\r'),
(15, 'Insurance', 'LIC Int - Rampal MB - 3580', '0000-00-00 00:00:00', '', 'Home\r'),
(16, 'BankAdmin', 'Check the reversal of the Payment of Nord VPN', '0000-00-00 00:00:00', '', 'Home\r'),
(17, 'rcPro', 'Sunita Mentorship - weekly review', '0000-00-00 00:00:00', '', 'Home\r'),
(18, 'LifeAdmin', 'Discussion with Geeta Gosai', '0000-00-00 00:00:00', 'Done', 'Home/Quarterly\r'),
(19, 'Travel', 'Book Jigayanshu Ticket Back to UAE for Visa', '0000-00-00 00:00:00', '', '\r'),
(20, 'HomeAdmin', 'Cancel Hot Star', '0000-00-00 00:00:00', 'Done', 'Not Required\r'),
(21, 'BankAdmin', 'Try Amazon.ae EIB 15% Offer', '0000-00-00 00:00:00', 'Done', '\r'),
(22, 'Top', 'Send 3 Lakh to India - Jan 20', '0000-00-00 00:00:00', 'Done', '\r'),
(23, 'Top', 'Send 3 Lakh to India - Feb 20', '0000-00-00 00:00:00', '', '\r'),
(24, 'Top', 'Send 3 Lakh to India - Mar 20', '0000-00-00 00:00:00', '', '\r'),
(28, 'Weekly', 'Credit Card Review', '0000-00-00 00:00:00', '', '\r'),
(29, 'Monthly', '\"Review Property Portflio', '0000-00-00 00:00:00', '', ''),
(30, 'BankAdmin', 'get refund of extra payment made - Holiday Me', '0000-00-00 00:00:00', 'Done', '\r'),
(31, 'Top', 'Send 5 Lakh to India', '0000-00-00 00:00:00', 'Done', '\r'),
(32, 'Top', 'Send 5 Lakh to India', '0000-00-00 00:00:00', 'Done', '\r'),
(33, 'India Visi', 'Visit Jiva Clinic - Sector 51', '0000-00-00 00:00:00', 'Done', '\r'),
(34, 'BankAdmin', 'Wipro Money Confirm', '0000-00-00 00:00:00', 'Done', 'Money Credited on 11-Sep-19\r'),
(35, 'Next India', '\"Aadhar Update for Rita', '0000-00-00 00:00:00', '', ''),
(37, 'LifeAdmin', 'Find Out detail for Traffice Fine', '0000-00-00 00:00:00', 'Done', 'Closed without taking action. will see on the next file.\r'),
(39, 'Top', 'Apply for Reimbursement - Office', '0000-00-00 00:00:00', 'Done ', '\r'),
(41, 'LifeAdmin', 'Transfer Money to India - Talk to GCC Exchange ', '0000-00-00 00:00:00', 'Done', '\r'),
(42, 'Insurance', 'Sri Lakshmi Linked in Recommendation', '0000-00-00 00:00:00', 'Done', 'Focus\r'),
(43, 'LifeAdmin', 'Jigayanshu Fees Payment', '0000-00-00 00:00:00', 'Done', 'Focus\r'),
(44, 'BankAdmin', 'Convert the payment into EMI - HolidayME', '0000-00-00 00:00:00', 'Done', '\r'),
(46, 'Now', '\"Rita Visa', '0000-00-00 00:00:00', '', ''),
(47, 'Top', 'Make Samba AED 2500', '0000-00-00 00:00:00', 'Done', '\r'),
(48, 'BankAdmin', 'Correct BankFAB Email Address', '0000-00-00 00:00:00', 'Done', 'Visiting Bank FAB\r'),
(49, 'BankAdmin', 'Unlock FABOnline WebSite', '0000-00-00 00:00:00', 'Done', '\r'),
(50, 'BankAdmin', 'Noor Refund Confirmation or Rejection', '0000-00-00 00:00:00', 'Done', 'No need to pursue this\r'),
(53, 'BankAdmin', 'call Deepak for support', '0000-00-00 00:00:00', 'Done', '\r'),
(55, 'Top', 'Return Curtains', '0000-00-00 00:00:00', 'Done', '\r'),
(56, 'Top', 'Pick Cloth from Raymond', '0000-00-00 00:00:00', 'Done', '\r'),
(57, 'Top', 'Buy Shoes for Self and Rita', '0000-00-00 00:00:00', 'Done', '\r'),
(58, 'Top', 'Search for Credit Cards', '0000-00-00 00:00:00', 'Done', 'Found by Rita - great relief\r'),
(59, 'HomeAdmin', 'Laptop Repair - Complain at VIP terminal', '0000-00-00 00:00:00', 'Done', '\r'),
(60, 'Health', 'UltraSound Scan and Routine Test', '0000-00-00 00:00:00', 'Done', '\r'),
(61, 'StockAdmin', '\"Pay Nilesh Rupee 300', '0000-00-00 00:00:00', '16-Nov-19', 'Done'),
(63, 'LifeAdmin', 'Cable Ordering for Jigu and jigu other shopping', '0000-00-00 00:00:00', 'Done', '\r'),
(64, 'VCP', 'Recommendation to Sree Lakshmi', '0000-00-00 00:00:00', 'Done', '\r'),
(65, 'LifeAdmin', 'Clear Sunita Money', '0000-00-00 00:00:00', 'Done', '\r'),
(67, 'Subscripti', 'Chess KID', '0000-00-00 00:00:00', 'Done', '\"Started on 13-Aug-19 paid $10'),
(73, 'LifeAdmin', '\"Top Up Jigu Pocket Expense Rupee 10', '0000-00-00 00:00:00', '17-Nov-19', 'Done'),
(74, 'BankAdmin', 'Noor Current  / Saving Account Activation', '0000-00-00 00:00:00', '', 'Dalma Mall - Noor Bank Branch\r'),
(75, 'BankAdmin', 'Call Noor Submit KYC', '0000-00-00 00:00:00', '', 'Dalma Mall - Noor Bank Branch\r'),
(76, 'HomeAdmin', 'Jigu Fees +  Cash Toppup + Send Cash to Jigu', '0000-00-00 00:00:00', 'Done', '\r'),
(77, 'BankAdmin', 'Emirate ID Update - Emirates Islamic Bank', '0000-00-00 00:00:00', '', 'Industrial A Mussafah -EIB Branch\r'),
(78, 'BrandRampa', 'CV Update', '0000-00-00 00:00:00', '', 'Home/Quarterly\r'),
(79, 'BrandRampa', 'Linked in Update', '0000-00-00 00:00:00', '', 'Home/Quarterly\r'),
(80, 'ShareAdmin', 'updated NG Portfolio', '0000-00-00 00:00:00', 'Done', '\"INR 670'),
(81, 'BrandRampa', 'FAB - Prepare One Page Profile', '0000-00-00 00:00:00', '', 'Home/Quarterly\r'),
(82, 'LifeAdmin', 'Review iPhone Could Space - Tell Jigu to Trim Space ', '0000-00-00 00:00:00', '', '\r'),
(83, 'Top', 'Appointment with Kotak - 2', '0000-00-00 00:00:00', '', '\r'),
(84, 'BankAdmin', 'Unlock Citi Bank Debit Card / Inernet Banking', '0000-00-00 00:00:00', '', 'Home\r'),
(85, 'EnjoyLife', 'Holiday Factory ', '0000-00-00 00:00:00', '', '\r'),
(86, 'HomeAdmin', 'Cancel Etisalat', '0000-00-00 00:00:00', 'Done', '\r'),
(87, 'LifeAdmin', 'Pay Etisalat - Every Month', '0000-00-00 00:00:00', '', 'Home\r'),
(88, 'BankAdmin', 'Confirm KYC for SBI', '0000-00-00 00:00:00', '', '\r'),
(89, 'BankAdmin', 'UpStocks - Close if Developer Facility Not There', '0000-00-00 00:00:00', '', 'Home\r'),
(90, 'Health', 'Next Medical Test UltraSound Scan and Routine Test', '0000-00-00 00:00:00', '', '\r'),
(91, 'India Visi', 'Udemy for Sunita', '0000-00-00 00:00:00', '', '\r'),
(92, 'BankAdmin', 'Print Document for Limit Increase', '0000-00-00 00:00:00', '', 'Home\r'),
(93, 'BankAdmin', 'Change Mobile No for Rita CBD Account', '0000-00-00 00:00:00', '', 'Home\r'),
(94, 'BankAdmin', 'EIB Limit Increase', '0000-00-00 00:00:00', '', 'Industrial Area Mussafah -EIB \r'),
(95, 'BankAdmin', 'ADIB Limit Increase', '0000-00-00 00:00:00', '', 'Dalma Mall - ADIB Branch\r'),
(96, 'India Visi', 'Aadhar Update for Jigyanshu', '0000-00-00 00:00:00', '', '\r'),
(97, 'LifeAdmin', 'Yearly Subscription of VPN', '0000-00-00 00:00:00', '', 'Decide to Renew or Not\r'),
(98, 'LifeAdmin', 'Viru Visa', '0000-00-00 00:00:00', '', '\r'),
(99, 'LifeAdmin', 'Rampal Visa', '0000-00-00 00:00:00', '', '\r'),
(100, 'LifeAdmin', 'Viru Passport', '0000-00-00 00:00:00', '', 'Actual Expiry 28-Jun-22\r'),
(101, 'LifeAdmin', 'Raghu Passport', '0000-00-00 00:00:00', '', 'Actual Expiry 27-Feb-23\r'),
(102, 'LifeAdmin', 'Jigu Passport', '0000-00-00 00:00:00', '', 'Actual Expiry 25-Mar-28\r'),
(103, 'LifeAdmin', 'Rita Passport', '0000-00-00 00:00:00', '', 'Actual Expiry 31-Mar-28\r'),
(104, 'LifeAdmin', 'Rampal Passport', '0000-00-00 00:00:00', '', 'Actual Expiry 23-Sep-29\r'),
(105, '', 'Finance', '0000-00-00 00:00:00', '', '\r'),
(106, '', 'Reading', '0000-00-00 00:00:00', '', '\r'),
(107, '', 'Money', '0000-00-00 00:00:00', '', '\r'),
(108, '', 'Close Reliance Money Account', '0000-00-00 00:00:00', '', '\r'),
(109, '', 'Close bForex', '0000-00-00 00:00:00', '', '\r'),
(110, '', 'Close Interactive broker or use ir', '0000-00-00 00:00:00', '', '\r'),
(111, '', 'Close xForex', '0000-00-00 00:00:00', '', '\r'),
(112, '', 'Consider implementing CCTV in home', '0000-00-00 00:00:00', '', '\r'),
(113, '', 'Monthly Fiance Review including insurance', '0000-00-00 00:00:00', '', '\r'),
(114, '', 'Stock', '0000-00-00 00:00:00', '', '\r'),
(115, '', 'HouseKeeping', '0000-00-00 00:00:00', '', '\r'),
(116, '', 'HouseKeeping', '0000-00-00 00:00:00', '', '\r'),
(117, '', 'HouseKeeping', '0000-00-00 00:00:00', '', '\r'),
(118, '', 'HouseKeeping', '0000-00-00 00:00:00', '', '\r'),
(119, '', 'HouseKeeping', '0000-00-00 00:00:00', '', '\r'),
(120, '', 'Old', '0000-00-00 00:00:00', '', '\r'),
(121, '', 'Old', '0000-00-00 00:00:00', '', '\r'),
(122, '', 'Old', '0000-00-00 00:00:00', '', '\r'),
(1, 'HomeAdmin', '46', '0000-00-00 00:00:00', 'Done', '\r'),
(2, 'LifeAdmin', 'Georgia Expense Tracking', '0000-00-00 00:00:00', 'Done', 'Home\r'),
(3, 'HomeAdmin', 'raghu tablet SIM', '0000-00-00 00:00:00', 'Done', 'Not required as wifi available\r'),
(4, 'HomeAdmin', 'Meet Dr. Motiyani', '0000-00-00 00:00:00', 'Done', '\r'),
(5, 'StockAdmin', 'Chestlind \n-----------\nCORPORATE OFFICE\nBhilwara tower, A-12, Sector - 1,\nNoida 201301 (NCR), Delhi, India,\nTel.: +91-120-4390300, Fax: +91-120-4277841\nWebsite: www.lnjbhilwara.com', '0000-00-00 00:00:00', 'Done', 'ECS Credit 7th March 2017 10615\n74\"\r\n6,StockAdmin,Essar Steel - lost the chance the company is delisted and sold,,Done,now nothing can be done with the share\r\n7,BankAdmin,\"Close the ADIB Etisalat Card, unless they make it free'),
(8, 'BankAdmin', 'Close the ADIB SPICE Card, if the Annual Fees is not Free', '0000-00-00 00:00:00', '', '\r'),
(9, 'Office', 'Lamya Tasks', '0000-00-00 00:00:00', '', '\r'),
(10, 'Office', 'T24 CR For Ben Charges', '0000-00-00 00:00:00', '', '\r'),
(11, 'LifeAdmin', 'Activate Entertainer', '0000-00-00 00:00:00', '', '\r'),
(12, 'LifeAdmin', 'Unsubscribe ozee', '0000-00-00 00:00:00', '', '\r'),
(13, 'BankAdmin', 'LIC India Payment', '0000-00-00 00:00:00', 'Done', '\r'),
(14, 'Insurance', 'LIC Int - Jigu Edu - 1106', '0000-00-00 00:00:00', '', 'Home\r'),
(15, 'Insurance', 'LIC Int - Rampal MB - 3580', '0000-00-00 00:00:00', '', 'Home\r'),
(16, 'BankAdmin', 'Check the reversal of the Payment of Nord VPN', '0000-00-00 00:00:00', '', 'Home\r'),
(17, 'rcPro', 'Sunita Mentorship - weekly review', '0000-00-00 00:00:00', '', 'Home\r'),
(18, 'LifeAdmin', 'Discussion with Geeta Gosai', '0000-00-00 00:00:00', 'Done', 'Home/Quarterly\r'),
(19, 'Travel', 'Book Jigayanshu Ticket Back to UAE for Visa', '0000-00-00 00:00:00', '', '\r'),
(20, 'HomeAdmin', 'Cancel Hot Star', '0000-00-00 00:00:00', 'Done', 'Not Required\r'),
(21, 'BankAdmin', 'Try Amazon.ae EIB 15% Offer', '0000-00-00 00:00:00', 'Done', '\r'),
(22, 'Top', 'Send 3 Lakh to India - Jan 20', '0000-00-00 00:00:00', 'Done', '\r'),
(23, 'Top', 'Send 3 Lakh to India - Feb 20', '0000-00-00 00:00:00', '', '\r'),
(24, 'Top', 'Send 3 Lakh to India - Mar 20', '0000-00-00 00:00:00', '', '\r'),
(28, 'Weekly', 'Credit Card Review', '0000-00-00 00:00:00', '', '\r'),
(29, 'Monthly', 'Review Property Portflio\nReview Insurance Portfolio\nSunita Rakhi + Bhai Dooj + Birthday\nClose not used forex trading accouts and have proof\nAadhar Card House Keeping\nOrganization\nActivate Rita / Rampal CBD Card\nInteractive Brokers-Save Money and Stress', '0000-00-00 00:00:00', '', '\r'),
(30, 'BankAdmin', 'get refund of extra payment made - Holiday Me', '0000-00-00 00:00:00', 'Done', '\r'),
(31, 'Top', 'Send 5 Lakh to India', '0000-00-00 00:00:00', 'Done', '\r'),
(32, 'Top', 'Send 5 Lakh to India', '0000-00-00 00:00:00', 'Done', '\r'),
(33, 'India Visi', 'Visit Jiva Clinic - Sector 51', '0000-00-00 00:00:00', 'Done', '\r'),
(34, 'BankAdmin', 'Wipro Money Confirm', '0000-00-00 00:00:00', 'Done', 'Money Credited on 11-Sep-19\r'),
(35, 'Next India', 'Aadhar Update for Rita,Rampal  (PAN/CARD)\nNew Aadhar Card for Viraj', '0000-00-00 00:00:00', '', '\r'),
(37, 'LifeAdmin', 'Find Out detail for Traffice Fine', '0000-00-00 00:00:00', 'Done', 'Closed without taking action. will see on the next file.\r'),
(39, 'Top', 'Apply for Reimbursement - Office', '0000-00-00 00:00:00', 'Done ', '\r'),
(41, 'LifeAdmin', 'Transfer Money to India - Talk to GCC Exchange ', '0000-00-00 00:00:00', 'Done', '\r'),
(42, 'Insurance', 'Sri Lakshmi Linked in Recommendation', '0000-00-00 00:00:00', 'Done', 'Focus\r'),
(43, 'LifeAdmin', 'Jigayanshu Fees Payment', '0000-00-00 00:00:00', 'Done', 'Focus\r'),
(44, 'BankAdmin', 'Convert the payment into EMI - HolidayME', '0000-00-00 00:00:00', 'Done', '\r'),
(46, 'Now', 'Rita Visa, Jigayanshu Visa\nLIC Money Re-imbursement\nClose Reliance Brokergae\nMaars Spell Bee Competetion - call school and find out detail', '0000-00-00 00:00:00', '', '\r'),
(47, 'Top', 'Make Samba AED 2500', '0000-00-00 00:00:00', 'Done', '\r'),
(48, 'BankAdmin', 'Correct BankFAB Email Address', '0000-00-00 00:00:00', 'Done', 'Visiting Bank FAB\r'),
(49, 'BankAdmin', 'Unlock FABOnline WebSite', '0000-00-00 00:00:00', 'Done', '\r'),
(50, 'BankAdmin', 'Noor Refund Confirmation or Rejection', '0000-00-00 00:00:00', 'Done', 'No need to pursue this\r'),
(53, 'BankAdmin', 'call Deepak for support', '0000-00-00 00:00:00', 'Done', '\r'),
(55, 'Top', 'Return Curtains', '0000-00-00 00:00:00', 'Done', '\r'),
(56, 'Top', 'Pick Cloth from Raymond', '0000-00-00 00:00:00', 'Done', '\r'),
(57, 'Top', 'Buy Shoes for Self and Rita', '0000-00-00 00:00:00', 'Done', '\r'),
(58, 'Top', 'Search for Credit Cards', '0000-00-00 00:00:00', 'Done', 'Found by Rita - great relief\r'),
(59, 'HomeAdmin', 'Laptop Repair - Complain at VIP terminal', '0000-00-00 00:00:00', 'Done', '\r'),
(60, 'Health', 'UltraSound Scan and Routine Test', '0000-00-00 00:00:00', 'Done', '\r'),
(61, 'StockAdmin', 'Pay Nilesh Rupee 300,000', '0000-00-00 00:00:00', 'Done', '\r'),
(63, 'LifeAdmin', 'Cable Ordering for Jigu and jigu other shopping', '0000-00-00 00:00:00', 'Done', '\r'),
(64, 'VCP', 'Recommendation to Sree Lakshmi', '0000-00-00 00:00:00', 'Done', '\r'),
(65, 'LifeAdmin', 'Clear Sunita Money', '0000-00-00 00:00:00', 'Done', '\r'),
(67, 'Subscripti', 'Chess KID', '0000-00-00 00:00:00', 'Done', 'Started on 13-Aug-19 paid $10, review next month whether to go for yearly subscription\"\r\n68,,,,,\r\n69,,,,,\r\n70,,,,,\r\n71,,,,,\r\n72,,,,,\r\n73,LifeAdmin,\"Top Up Jigu Pocket Expense Rupee 10,000'),
(74, 'BankAdmin', 'Noor Current  / Saving Account Activation', '0000-00-00 00:00:00', '', 'Dalma Mall - Noor Bank Branch\r'),
(75, 'BankAdmin', 'Call Noor Submit KYC', '0000-00-00 00:00:00', '', 'Dalma Mall - Noor Bank Branch\r'),
(76, 'HomeAdmin', 'Jigu Fees +  Cash Toppup + Send Cash to Jigu', '0000-00-00 00:00:00', 'Done', '\r'),
(77, 'BankAdmin', 'Emirate ID Update - Emirates Islamic Bank', '0000-00-00 00:00:00', '', 'Industrial A Mussafah -EIB Branch\r'),
(78, 'BrandRampa', 'CV Update', '0000-00-00 00:00:00', '', 'Home/Quarterly\r'),
(79, 'BrandRampa', 'Linked in Update', '0000-00-00 00:00:00', '', 'Home/Quarterly\r'),
(80, 'ShareAdmin', 'updated NG Portfolio', '0000-00-00 00:00:00', 'Done', '\"INR 670,000 Balance with Nilesh\"\r\n81,BrandRampal,FAB - Prepare One Page Profile,11-Jan-20,,Home/Quarterly\r\n82,LifeAdmin,Review iPhone Could Space - Tell Jigu to Trim Space ,11-Jan-20,,\r\n83,Top,Appointment with Kotak - 2,11-Jan-20,,\r\n84,BankAdmin,Unlock C');
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
