// Offline fallback: the Khanna (Punjab) demo district, same as the server's khanna_demo.json.
// Coordinates are approximate, in km from Khanna Grain Market.
window.SG_DATA = (function () {
  const villages = {"Khanna Grain Market": [0.0, 0.0], "Samrala": [-3.1, 14.5], "Doraha": [-19.2, 10.4], "Payal": [-14.7, 1.9], "Amloh": [1.0, -10.9], "Sirhind": [15.2, -6.9], "Malerkotla": [-32.7, -19.3], "Mandi Gobindgarh": [7.4, -4.1], "Machhiwara": [-2.4, 23.6], "Khamanon": [12.7, 12.4], "Bija": [-4.5, 5.7]};
  const MANDI = "Khanna Grain Market";
  const W1 = "Tomorrow 5-7 AM", W2 = "Tomorrow 9-11 AM";
  const requests = [
    {"id": "R1", "shipper": "Gurpreet Singh", "goods": "Paddy", "kg": 1500, "from": "Samrala", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": false, "type": "out"},
    {"id": "R2", "shipper": "Harjinder Kaur", "goods": "Potato", "kg": 600, "from": "Samrala", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": false, "type": "out"},
    {"id": "R3", "shipper": "Balwinder Singh", "goods": "Paddy", "kg": 1200, "from": "Doraha", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": false, "type": "out"},
    {"id": "R4", "shipper": "Sukhdev Singh", "goods": "Cauliflower", "kg": 400, "from": "Payal", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": true, "type": "out"},
    {"id": "R5", "shipper": "Manjit Kaur", "goods": "Milk cans", "kg": 300, "from": "Bija", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": true, "type": "out"},
    {"id": "R6", "shipper": "Jaspal Singh", "goods": "Peas", "kg": 350, "from": "Amloh", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": true, "type": "out"},
    {"id": "R7", "shipper": "Kuldeep Singh", "goods": "Potato", "kg": 800, "from": "Sirhind", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": false, "type": "out"},
    {"id": "R8", "shipper": "Amrik Singh", "goods": "Paddy", "kg": 1800, "from": "Malerkotla", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": false, "type": "out"},
    {"id": "R9", "shipper": "Ravinder Kaur", "goods": "Kinnow", "kg": 500, "from": "Mandi Gobindgarh", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": true, "type": "out"},
    {"id": "R10", "shipper": "Satnam Singh", "goods": "Cauliflower", "kg": 300, "from": "Machhiwara", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": true, "type": "out"},
    {"id": "R11", "shipper": "Paramjit Singh", "goods": "Paddy", "kg": 1400, "from": "Khamanon", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": false, "type": "out"},
    {"id": "R12", "shipper": "Navdeep Kaur", "goods": "Peas", "kg": 250, "from": "Doraha", "to": "Khanna Grain Market", "window": "Tomorrow 5-7 AM", "perishable": true, "type": "out"},
    {"id": "R13", "shipper": "Lakhwinder Singh", "goods": "Maize", "kg": 900, "from": "Payal", "to": "Khanna Grain Market", "window": "Tomorrow 9-11 AM", "perishable": false, "type": "out"},
    {"id": "R14", "shipper": "Gurmeet Kaur", "goods": "Potato", "kg": 700, "from": "Machhiwara", "to": "Khanna Grain Market", "window": "Tomorrow 9-11 AM", "perishable": false, "type": "out"},
    {"id": "R15", "shipper": "Hardeep Singh", "goods": "Mustard", "kg": 500, "from": "Amloh", "to": "Khanna Grain Market", "window": "Tomorrow 9-11 AM", "perishable": false, "type": "out"},
    {"id": "R16", "shipper": "Baljit Singh", "goods": "Paddy", "kg": 1100, "from": "Sirhind", "to": "Khanna Grain Market", "window": "Tomorrow 9-11 AM", "perishable": false, "type": "out"},
  ];
  const backhauls = [
    {"id": "B1", "shipper": "Khanna Khad Bhandar", "goods": "DAP fertiliser", "kg": 800, "from": "Khanna Grain Market", "to": "Samrala", "window": "Return leg", "perishable": false, "type": "back"},
    {"id": "B2", "shipper": "Punjab Agro Inputs", "goods": "Urea", "kg": 600, "from": "Khanna Grain Market", "to": "Doraha", "window": "Return leg", "perishable": false, "type": "back"},
    {"id": "B3", "shipper": "Kisan Seed Store", "goods": "Wheat seed", "kg": 500, "from": "Khanna Grain Market", "to": "Malerkotla", "window": "Return leg", "perishable": false, "type": "back"},
    {"id": "B4", "shipper": "Verka Feed Depot", "goods": "Cattle feed", "kg": 400, "from": "Khanna Grain Market", "to": "Bija", "window": "Return leg", "perishable": false, "type": "back"},
    {"id": "B5", "shipper": "Sirhind Agro", "goods": "Wheat seed", "kg": 450, "from": "Khanna Grain Market", "to": "Sirhind", "window": "Return leg", "perishable": false, "type": "back"},
    {"id": "B6", "shipper": "Gobindgarh Traders", "goods": "Groceries", "kg": 300, "from": "Khanna Grain Market", "to": "Mandi Gobindgarh", "window": "Return leg", "perishable": false, "type": "back"},
    {"id": "B7", "shipper": "Amloh Khad Store", "goods": "Urea", "kg": 500, "from": "Khanna Grain Market", "to": "Amloh", "window": "Return leg", "perishable": false, "type": "back"},
    {"id": "B8", "shipper": "Machhiwara Agri", "goods": "DAP fertiliser", "kg": 700, "from": "Khanna Grain Market", "to": "Machhiwara", "window": "Return leg", "perishable": false, "type": "back"},
  ];
  const vehicles = [
    {"id": "V1", "owner": "Gurdev Singh", "type": "Mini truck", "reg": "PB-10 C 4412", "cap": 3000, "base": "Samrala"},
    {"id": "V2", "owner": "Jagtar Singh", "type": "Mini truck", "reg": "PB-26 C 1180", "cap": 3000, "base": "Payal"},
    {"id": "V3", "owner": "Sukhwinder Singh", "type": "Tempo", "reg": "PB-10 C 2231", "cap": 2000, "base": "Doraha"},
    {"id": "V4", "owner": "Rajinder Singh", "type": "Pickup", "reg": "PB-23 P 7710", "cap": 1500, "base": "Sirhind"},
    {"id": "V5", "owner": "Mohinder Singh", "type": "Mini truck", "reg": "PB-28 C 3309", "cap": 3000, "base": "Malerkotla"},
    {"id": "V6", "owner": "Iqbal Khan", "type": "Tempo", "reg": "PB-28 C 5521", "cap": 2000, "base": "Malerkotla"},
    {"id": "V7", "owner": "Harpal Singh", "type": "Pickup", "reg": "PB-10 P 6644", "cap": 1500, "base": "Machhiwara"},
    {"id": "V8", "owner": "Bhupinder Singh", "type": "Mini truck", "reg": "PB-23 M 9081", "cap": 1000, "base": "Amloh"},
    {"id": "V9", "owner": "Darshan Singh", "type": "Tempo", "reg": "PB-26 C 4470", "cap": 2000, "base": "Khamanon"},
    {"id": "V10", "owner": "Kewal Krishan", "type": "Pickup", "reg": "PB-23 P 1290", "cap": 1500, "base": "Mandi Gobindgarh"},
  ];
  return { villages, MANDI, requests, backhauls, vehicles, W1, W2 };
})();
