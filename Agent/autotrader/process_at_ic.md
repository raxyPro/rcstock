process of autotrade icici
1. read the json and load all the paramters into memory
2. see if the strategy is ready to execute today by checking all the parameters
3. load open positions
4. load orders
5. loop all trade for the strategy
6. if the trade is found in open position then skip it
7. if the trade is found in trade log then skip it
8. if trade is not found in pos and order both then execute and wait till the status is executed
9. repease for all trades
10. determine if all trades in open position
11. then calcualte the PL and see SL adn Target
12. if exit condition met then start existing  in the order that is determined in the strategy file (there should a field called order)

status ="readyToExecute" - first status to check
"Start" - ready to execute strategy
"entryCompleted"
"Monitoring"
"StopLossMet"
"TargetMet"
"ExitStarted"
"ExitCompleted"
"Finish"
