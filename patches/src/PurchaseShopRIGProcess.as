package gaia.moga.shop.service
{
   import com.gaiaonline.monster.model.MonsterModel;
   import com.gaiaonline.monster.model.vo.StoreItemVO;
   import com.gaiaonline.monster.service.GSIDataService;
   import com.gaiaonline.monster.service.TextService;
   import com.gaiaonline.monster.service.process.BuyItem;
   import com.gaiaonline.monster.service.process.GSIProcess;
   import gaia.moga.assets.MonsterAssetsFactory;
   import gaia.moga.inventory.model.InventoryModel;
   import gaia.moga.items.model.ItemFactory;
   import gaia.moga.monster.model.MogaFactory;
   import gaia.moga.shop.model.StoreRIGVO;

   public class PurchaseShopRIGProcess extends GSIProcess
   {

      private static const SUMMONS_TYPE:String = "12";

      [Inject]
      public var server:GSIDataService;

      [Inject]
      public var monsterAssets:MonsterAssetsFactory;

      [Inject]
      public var itemFactory:ItemFactory;

      [Inject]
      public var inventoryFactory:InventoryModel;

      [Inject]
      public var mogaFactory:MogaFactory;

      [Inject]
      public var text:TextService;

      [Inject]
      public var buyProcess:BuyItem;

      public var prize:StoreRIGVO;

      public var rig:StoreItemVO;

      // PATCH: a 10-spin returns several Moga ({success: {list: [best, ...]}}). The first is shown as usual; the
      // rest wait here and PurchaseShopRigPrizeMediator shows them one by one as each prize screen closes.
      public static var queue:Array = [];

      public function PurchaseShopRIGProcess()
      {
         super("PurchaseStoreRIGProcess");
      }

      override protected function onInit() : void
      {
         var _loc1_:int = this.rig.itemID;
         this.server.openRIG(this,_loc1_);
      }

      override protected function parse(param1:Object) : Boolean
      {
         var _loc2_:String = null;
         var _loc3_:int = 0;
         var _loc4_:int = 0;
         var _loc5_:Object = null;
         var _loc6_:Object = null;
         var _loc7_:MonsterModel = null;
         PurchaseShopRIGProcess.queue = [];
         if(param1.success && param1.success.list is Array && param1.success.list.length > 0)
         {
            this.applyDescriptions(param1.success.descriptions);
            return this.parseList(param1.success.list,param1.success.pity);
         }
         this.prize = new StoreRIGVO();
         this.prize.rigID = this.rig.itemID;
         this.prize.quantity = param1.success.quantity;
         if(param1.success.props)
         {
            this.prize.id = param1.success.props.id;
            _loc2_ = this.text.getText("STORE_RIG_I_" + param1.success.props.id);
            this.prize.msg = _loc2_;
            this.prize.header = this.prize.quantity + "x " + param1.success.props.name;
            this.prize.prizeIcon = this.itemFactory.read(this.prize.id).asset;
            if(param1.success.props.type == SUMMONS_TYPE)
            {
               this.prize.offsetX = -40;
               this.prize.offsetY = -40;
               this.prize.resize = 1;
            }
            else
            {
               this.prize.resize = 3.37;
               this.prize.offsetX = 0;
               this.prize.offsetY = 0;
            }
            _loc3_ = this.inventoryFactory.getItem(this.prize.id).quantity;
            _loc4_ = _loc3_ + this.prize.quantity;
            this.inventoryFactory.setItem(this.prize.id,_loc4_);
            return true;
         }
         var _loc8_:int = 0;
         var _loc9_:* = param1.success;
         for(_loc5_ in _loc9_)
         {
            this.prize.id = param1.success[_loc5_].monster_id;
            this.prize.msg = this.text.getText("STORE_RIG_M_" + param1.success[_loc5_].monster_id);
            this.prize.header = param1.success[_loc5_].name;
            this.prize.prizeIcon = this.monsterAssets.monsterLargeByID(this.prize.id);
            this.prize.resize = 1;
            this.prize.offsetX = -20;
            this.prize.offsetY = 100;
            _loc6_ = param1.success[_loc5_];
            _loc7_ = this.mogaFactory.create(_loc6_);
            this.prize.moga = _loc7_;
            return true;
         }
         return false;
      }

      private function mogaPrize(param1:Object, param2:String, param3:String) : StoreRIGVO
      {
         var _loc3_:StoreRIGVO = new StoreRIGVO();
         _loc3_.rigID = this.rig.itemID;
         _loc3_.quantity = 1;
         _loc3_.id = param1.monster_id;
         _loc3_.msg = this.text.getText("STORE_RIG_M_" + param1.monster_id) || "You got a moga!";
         if(param3)
         {
            _loc3_.msg += "<br><br><b>" + param3 + "</b>";
         }
         _loc3_.header = param1.name + param2;
         _loc3_.prizeIcon = this.monsterAssets.monsterLargeByID(_loc3_.id);
         _loc3_.resize = 1;
         _loc3_.offsetX = -20;
         _loc3_.offsetY = 100;
         return _loc3_;
      }

      // PATCH: the server sends fresh shop texts (with the pity counter) for the spun item; items.txt is only read at start.
      private function applyDescriptions(param1:Object) : void
      {
         var _loc2_:String = null;
         var _loc3_:* = null;
         for(_loc2_ in param1)
         {
            _loc3_ = this.itemFactory.read(uint(_loc2_));
            if(_loc3_)
            {
               _loc3_.description = param1[_loc2_];
            }
         }
      }
      
      private function parseList(param1:Array, param2:String) : Boolean
      {
         var _loc2_:int = 0;
         var _loc3_:StoreRIGVO = null;
         var _loc4_:String = null;
         var _loc5_:MonsterModel = null;
         while(_loc2_ < param1.length)
         {
            _loc4_ = param1.length > 1 ? "  (" + (_loc2_ + 1) + "/" + param1.length + ")" : "";
            _loc3_ = this.mogaPrize(param1[_loc2_],_loc4_,param2);
            _loc5_ = this.mogaFactory.create(param1[_loc2_]);
            if(_loc2_ == 0)
            {
               _loc3_.moga = _loc5_;
               this.prize = _loc3_;
            }
            else
            {
               PurchaseShopRIGProcess.queue.push(_loc3_);
            }
            _loc2_++;
         }
         return true;
      }
   }
}

